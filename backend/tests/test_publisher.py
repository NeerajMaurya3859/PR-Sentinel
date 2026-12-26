"""Publishing against an in-memory fake of the GitHub endpoints we call."""
import json

import httpx
import pytest
from celery.exceptions import Retry

from app.db.models import AnalysisRun, Finding
from app.db.session import new_session
from app.github.client import PUBLISH_PERMISSIONS, GitHubClient
from app.worker import requeue as requeue_module
from app.worker.tasks import publish_results

HEAD = "b" * 40
BOT, PERSON = {"type": "Bot"}, {"type": "User"}


class FakeGitHub:
    def __init__(self):
        self.head, self.reviews, self.comments, self.checks = HEAD, [], [], []
        self.reject_inline = self.down = False

    def __call__(self, request):
        path, method = request.url.path, request.method
        body = json.loads(request.content) if request.content else None
        if self.down:
            return httpx.Response(502)
        if path.endswith("/check-runs") and method == "GET":
            return httpx.Response(200, json={"check_runs": self.checks})
        if path.endswith("/check-runs"):
            self.checks.append({"id": 11, **body})
            return httpx.Response(201, json={"id": 11})
        if "/check-runs/" in path:
            self.checks[0].update(body)
            return httpx.Response(200, json={"id": 11})
        if path.endswith("/reviews") and method == "GET":
            return httpx.Response(200, json=self.reviews)
        if path.endswith("/reviews"):
            if self.reject_inline and body["comments"]:
                return httpx.Response(422)
            self.reviews.append({"id": 100 + len(self.reviews), "user": BOT, **body})
            self.comments += [{**c, "user": BOT} for c in body["comments"]]
            return httpx.Response(200, json={"id": self.reviews[-1]["id"]})
        if path.endswith("/comments"):
            return httpx.Response(200, json=self.comments)
        assert path == "/repos/me/demo/pulls/7", path
        return httpx.Response(200, json={"head": {"sha": self.head}})


@pytest.fixture
def github(monkeypatch):
    fake = FakeGitHub()

    def factory(installation_id, repository_id, permissions):
        assert permissions == PUBLISH_PERMISSIONS
        return GitHubClient("t", httpx.MockTransport(fake))

    monkeypatch.setattr("app.worker.tasks.github_client", factory)
    return fake


@pytest.fixture
def analysed(send, queued):
    send()

    def make(findings=True, level="high"):
        with new_session() as session:
            run = session.get(AnalysisRun, queued[0])
            run.status, run.publish_status, run.risk_level = "completed", "pending", level
            if findings:
                session.add(Finding(run_id=run.id, source="semgrep", rule_id="py-eval-exec",
                                    severity="high", file_path="a.py", line=3, end_line=3,
                                    message="eval is risky", in_diff=True, comment_line=3))
            session.commit()
            return run.id
    return make


def stored(run_id):
    with new_session() as session:
        return session.get(AnalysisRun, run_id)


def republish(run_id):
    with new_session() as session:
        session.get(AnalysisRun, run_id).publish_status = "pending"
        session.commit()
    publish_results(run_id)


def test_posts_check_run_and_inline_comment_once(github, analysed):
    run_id = analysed()
    publish_results(run_id)
    republish(run_id)  # as after a crash between posting and saving
    assert len(github.reviews) == 1 and len(github.checks) == 1
    review = github.reviews[0]
    assert review["event"] == "COMMENT" and review["commit_id"] == HEAD
    assert [(c["path"], c["line"], c["side"]) for c in review["comments"]] == [("a.py", 3, "RIGHT")]
    assert f"/blob/{HEAD}/a.py#L3" in review["body"]
    assert github.checks[0]["conclusion"] == "neutral"
    run = stored(run_id)
    assert (run.publish_status, run.check_run_id, run.review_id) == ("published", 11, 100)


def test_clean_pr_gets_only_a_check_run(github, analysed):
    publish_results(analysed(findings=False, level="none"))
    assert github.reviews == [] and github.checks[0]["conclusion"] == "success"


def test_outdated_commit_gets_no_review(github, analysed):
    github.head = "c" * 40
    publish_results(analysed())
    assert github.reviews == [] and len(github.checks) == 1


def test_rejected_inline_comment_falls_back_to_summary(github, analysed):
    github.reject_inline = True
    publish_results(analysed())
    assert github.reviews[0]["comments"] == []


@pytest.mark.parametrize("author,expected", [(BOT, 0), (PERSON, 1)])
def test_existing_comment_is_not_repeated_but_only_if_ours(github, analysed, author, expected):
    github.comments = [{"path": "a.py", "line": 3, "user": author,
                        "body": "x\n<!-- pr-sentinel:rule=py-eval-exec -->"}]
    publish_results(analysed())
    assert len(github.reviews[0]["comments"]) == expected


def test_outage_retries_and_requeue_recovers(github, analysed, monkeypatch):
    run_id = analysed()
    github.down = True

    def fake_retry(**_):
        raise Retry()

    monkeypatch.setattr(publish_results, "retry", fake_retry)
    with pytest.raises(Retry):
        publish_results(run_id)
    assert stored(run_id).publish_status == "pending"
    sent: list[int] = []
    monkeypatch.setattr(requeue_module, "enqueue_publish", sent.append)
    monkeypatch.setattr(requeue_module, "enqueue_analysis", lambda _: None)
    requeue_module.requeue()
    assert sent == [run_id]
