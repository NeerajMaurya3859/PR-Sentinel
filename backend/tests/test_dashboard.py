"""Login, access scoping and the read API."""
import hashlib
from datetime import datetime, timedelta, timezone

import httpx
import pytest
from fastapi.testclient import TestClient

from app.api import auth
from app.config import get_settings
from app.db.models import (AnalysisRun, AuditEvent, DashboardSession, Finding, Installation,
                           PullRequest, Repository, ScannerResult)
from app.db.session import new_session
from app.main import app

PUBLIC = "http://localhost:5173"


@pytest.fixture(autouse=True)
def login_settings(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "github_client_id", "client-id")
    monkeypatch.setattr(settings, "github_client_secret", __import__("pydantic").SecretStr("client-secret"))
    monkeypatch.setattr(settings, "public_url", PUBLIC)


@pytest.fixture
def seeded():
    """Two repositories with one finished run each. Returns their ids."""
    with new_session() as db:
        db.add(Installation(id=1))
        db.flush()
        out = {}
        for repo_id, name in ((10, "me/mine"), (20, "other/theirs")):
            db.add(Repository(id=repo_id, installation_id=1, full_name=name, private=True))
            db.flush()
            pr = PullRequest(repository_id=repo_id, number=3, title=f"PR in {name}", state="open")
            db.add(pr)
            db.flush()
            run = AnalysisRun(pull_request_id=pr.id, base_sha="a" * 40, head_sha="b" * 40,
                              analysis_version="1", status="completed", risk_level="critical",
                              publish_status="published", finished_at=datetime.now(timezone.utc),
                              summary={"files_scanned": ["a b.py"], "skipped": [
                                  {"path": "x.png", "reason": "binary"}],
                                  "changed_symbols": {"a b.py": ["load"]},
                                  "ai": {"status": "ok", "model": "m", "tokens_in": 5}})
            db.add(run)
            db.flush()
            db.add(ScannerResult(run_id=run.id, scanner="gitleaks", status="ok", finding_count=1))
            for source, rule, sev, in_diff, extra in (
                    ("gitleaks", "github-pat", "high", True, {}),
                    ("semgrep", "py-unsafe-yaml", "high", True, {}),
                    ("semgrep", "py-weak-hash", "medium", False, {}),  # old line: not counted
                    ("ai", "ai-logic", "low", True, {"confidence": "medium", "evidence": "x - y",
                                                     "impact": "i", "suggestion": "s"})):
                db.add(Finding(run_id=run.id, source=source, rule_id=rule, severity=sev,
                               file_path="a b.py", line=4, end_line=4, message="m",
                               in_diff=in_diff, comment_line=4, **extra))
            out[name] = (repo_id, pr.id, run.id)
        db.commit()
    return out


def make_session(repo_ids, hours=8, login="octo"):
    token = f"tok-{login}-{hours}"
    with new_session() as db:
        db.add(DashboardSession(token_hash=hashlib.sha256(token.encode()).hexdigest(),
                                github_user_id=7, login=login, avatar_url=None,
                                repository_ids=repo_ids,
                                expires_at=datetime.now(timezone.utc) + timedelta(hours=hours)))
        db.commit()
    client = TestClient(app)
    client.cookies.set(auth.SESSION_COOKIE, token)
    return client


# ---- sign-in -----------------------------------------------------------------------------------

def github_mock(request: httpx.Request):
    path = request.url.path
    if path == "/login/oauth/access_token":
        form = dict(x.split("=") for x in request.content.decode().split("&"))
        assert form["client_secret"] == "client-secret"
        if form["code"] != "good-code":  # GitHub answers 200 with an error body
            return httpx.Response(200, json={"error": "bad_verification_code"})
        return httpx.Response(200, json={"access_token": "USER-TOKEN-1"})
    assert request.headers["authorization"] == "Bearer USER-TOKEN-1"
    if path == "/user":
        return httpx.Response(200, json={"id": 7, "login": "octo",
                                         "avatar_url": "https://avatars.githubusercontent.com/u/7"})
    if path == "/user/installations":
        return httpx.Response(200, json={"installations": [{"id": 1}]})
    if path == "/user/installations/1/repositories":
        return httpx.Response(200, json={"repositories": [{"id": 10}]})
    return httpx.Response(404)


def sign_in(client, monkeypatch, code="good-code"):
    monkeypatch.setattr(auth, "_transport", httpx.MockTransport(github_mock))
    login = client.get("/auth/github/login", follow_redirects=False)
    state = client.cookies.get(auth.STATE_COOKIE)
    return login, client.get("/auth/github/callback", params={"code": code, "state": state},
                             follow_redirects=False)


def test_login_redirects_to_github_with_state(client):
    response = client.get("/auth/github/login", follow_redirects=False)
    location = response.headers["location"]
    assert location.startswith("https://github.com/login/oauth/authorize?client_id=client-id")
    assert "redirect_uri=http%3A%2F%2Flocalhost%3A5173%2Fauth%2Fgithub%2Fcallback" in location
    assert client.cookies.get(auth.STATE_COOKIE) in location
    assert "httponly" in response.headers["set-cookie"].lower()


def test_full_sign_in_scopes_user_and_stores_no_github_token(client, monkeypatch, seeded):
    _, done = sign_in(client, monkeypatch)
    assert done.status_code == 302 and done.headers["location"] == PUBLIC + "/"
    me = client.get("/auth/me").json()
    assert me == {"login": "octo", "avatar_url": "https://avatars.githubusercontent.com/u/7",
                  "repository_count": 1}
    assert [r["full_name"] for r in client.get("/api/v1/repositories").json()] == ["me/mine"]
    with new_session() as db:
        row = db.query(DashboardSession).one()
        assert "USER-TOKEN-1" not in repr(row.__dict__) and row.repository_ids == [10]
        assert db.query(AuditEvent).filter_by(event_type="dashboard.login").count() == 1
    assert client.post("/auth/logout").status_code == 204
    assert client.get("/auth/me").status_code == 401  # cookie cleared and row deleted


@pytest.mark.parametrize("params", [{"code": "good-code", "state": "wrong"}, {"code": "x"}, {}])
def test_callback_rejects_missing_or_wrong_state(client, monkeypatch, params):
    client.get("/auth/github/login", follow_redirects=False)
    response = client.get("/auth/github/callback", params=params, follow_redirects=False)
    assert response.headers["location"] == PUBLIC + "/login?error=state"
    assert not client.cookies.get(auth.SESSION_COOKIE)


def test_denied_and_failed_exchange_return_to_login(client, monkeypatch):
    assert client.get("/auth/github/callback", params={"error": "access_denied"},
                      follow_redirects=False).headers["location"].endswith("error=denied")
    _, response = sign_in(client, monkeypatch, code="bad-code")  # mock asserts, so GitHub "fails"
    assert response.headers["location"].endswith("error=github")


def test_login_not_configured(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "github_client_id", None)
    assert client.get("/auth/github/login", follow_redirects=False).headers["location"].endswith(
        "error=not_configured")


# ---- access control -----------------------------------------------------------------------------

API = ["/api/v1/overview", "/api/v1/repositories", "/api/v1/pull-requests", "/api/v1/runs",
       "/api/v1/runs/1", "/api/v1/settings"]


@pytest.mark.parametrize("url", API)
def test_every_endpoint_requires_sign_in(client, url):
    response = client.get(url)
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "not_authenticated"


def test_expired_session_is_rejected(seeded):
    client = make_session([10], hours=-1)
    assert client.get("/api/v1/overview").status_code == 401


def test_user_never_sees_other_repositories(seeded):
    client = make_session([10])
    _, _, other_run = seeded["other/theirs"]
    assert client.get(f"/api/v1/runs/{other_run}").status_code == 404
    assert [p["repository"] for p in client.get("/api/v1/pull-requests").json()["items"]] == ["me/mine"]
    assert client.get("/api/v1/runs?repository_id=20").json() == {"total": 0, "items": []}
    assert client.get("/api/v1/overview").json()["repositories"] == 1
    assert make_session([], login="nobody").get("/api/v1/overview").json()["pull_requests"] == 0


# ---- data ---------------------------------------------------------------------------------------

def test_overview_counts_only_changed_lines(seeded):
    data = make_session([10, 20]).get("/api/v1/overview").json()
    assert data["repositories"] == 2 and data["pull_requests_analyzed"] == 2
    assert data["findings"] == {"high": 4, "medium": 0, "low": 2}  # the old-line medium is excluded
    assert data["exposed_secrets"] == 2
    assert data["findings_by_source"] == {"gitleaks": 2, "semgrep": 2, "ai": 2}
    assert data["pr_risk_levels"] == {"critical": 2} and data["run_statuses"] == {"completed": 2}
    assert len(data["runs_per_day"]) == 30 and data["runs_per_day"][-1]["total"] == 2
    assert len(data["findings_per_day"]) == 30
    assert {k: v for k, v in data["findings_per_day"][-1].items() if k != "date"} == {
        "critical": 2, "high": 2, "medium": 0, "low": 2}  # secrets are critical and not repeated under high
    assert all(sum(v for k, v in d.items() if k != "date") == 0 for d in data["findings_per_day"][:-1])
    assert len(data["recent_runs"]) == 2


def test_run_detail_shape_and_links(seeded):
    _, pr_id, run_id = seeded["me/mine"]
    data = make_session([10]).get(f"/api/v1/runs/{run_id}").json()
    assert data["repository"] == "me/mine" and data["pull_request_url"] == "https://github.com/me/mine/pull/3"
    assert data["ai"]["model"] == "m" and data["files_scanned"] == 1
    assert data["skipped_files"] == [{"path": "x.png", "reason": "binary"}]
    assert data["scanners"][0]["scanner"] == "gitleaks"
    sources = [(f["source"], f["rule_id"], f["counted"]) for f in data["all_findings"]]
    assert sorted(sources) == sorted([("gitleaks", "github-pat", True), ("semgrep", "py-unsafe-yaml", True),
                                      ("semgrep", "py-weak-hash", False), ("ai", "ai-logic", True)])
    assert [f["severity"] for f in data["all_findings"]] == ["high", "high", "medium", "low"]
    assert data["all_findings"][0]["github_url"] == f"https://github.com/me/mine/blob/{'b' * 40}/a%20b.py#L4"
    ai = [f for f in data["all_findings"] if f["source"] == "ai"][0]
    assert (ai["confidence"], ai["evidence"], ai["suggestion"]) == ("medium", "x - y", "s")
    assert data["findings"] == {"high": 2, "medium": 0, "low": 1}


def test_lists_filters_and_pagination(seeded):
    client = make_session([10, 20])
    assert client.get("/api/v1/pull-requests?limit=1").json()["total"] == 2
    assert len(client.get("/api/v1/pull-requests?limit=1&offset=1").json()["items"]) == 1
    page = client.get("/api/v1/runs?status=failed").json()
    assert page == {"total": 0, "items": []}
    assert client.get("/api/v1/runs?status=bogus").status_code == 422
    assert client.get("/api/v1/runs?limit=1000").status_code == 422
    pr = client.get("/api/v1/pull-requests").json()["items"][0]
    assert pr["latest_run"]["findings"]["high"] == 2 and pr["url"].startswith("https://github.com/")
    repos = {r["full_name"]: r for r in client.get("/api/v1/repositories").json()}
    assert repos["me/mine"]["pull_request_count"] == 1 and repos["me/mine"]["run_count"] == 1


def test_settings_never_contains_secrets(seeded, monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "llm_base_url", "https://generativelanguage.googleapis.com/v1beta/openai/")
    monkeypatch.setattr(settings, "llm_model", "gemini-x")
    monkeypatch.setattr(settings, "llm_api_key", __import__("pydantic").SecretStr("SECRET-LLM-KEY"))
    text = make_session([10]).get("/api/v1/settings").text
    assert "SECRET-LLM-KEY" not in text and "client-secret" not in text and "test-secret" not in text
    data = __import__("json").loads(text)
    assert data["ai_enabled"] and data["ai_model"] == "gemini-x"
    assert data["ai_provider_host"] == "generativelanguage.googleapis.com"
    assert data["login_configured"] and data["accessible_repositories"] == 1
