"""Sign in with GitHub. A user sees only repositories where the app is installed and they have access.

Flow: /auth/github/login -> GitHub -> /auth/github/callback -> session cookie.
The GitHub user token is used once during the callback and then discarded.
"""
import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, Request, Response
from fastapi.responses import RedirectResponse
from pydantic import BaseModel
from sqlalchemy import delete

from app.api.errors import ApiError
from app.config import get_settings
from app.db.models import AppUser, AuditEvent, DashboardSession
from app.db.session import new_session

router = APIRouter(tags=["auth"])

SESSION_COOKIE = "sentinel_session"
STATE_COOKIE = "sentinel_oauth_state"
GITHUB_WEB = "https://github.com"
GITHUB_API = "https://api.github.com"
MAX_PAGES = 10
MAX_INSTALLATIONS = 50
AVATAR_PREFIX = "https://avatars.githubusercontent.com/"

# Replaced in tests so no real network call is made.
_transport: httpx.BaseTransport | None = None


@dataclass(frozen=True)
class CurrentUser:
    github_user_id: int
    login: str
    avatar_url: str | None
    repository_ids: list[int]


class UserOut(BaseModel):
    login: str
    avatar_url: str | None
    repository_count: int
    is_admin: bool = False


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _secure() -> bool:
    return get_settings().public_url.startswith("https://")


def _callback_url() -> str:
    return get_settings().public_url.rstrip("/") + "/auth/github/callback"


def _to_login_page(error: str) -> RedirectResponse:
    response = RedirectResponse(f"{get_settings().public_url.rstrip('/')}/login?error={error}", 302)
    response.delete_cookie(STATE_COOKIE, path="/")
    return response


def current_user(request: Request) -> CurrentUser:
    """Dependency: the signed-in user, or a 401."""
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        with new_session() as db:
            row = db.get(DashboardSession, _hash(token))
            if row and row.expires_at > datetime.now(timezone.utc):
                return CurrentUser(row.github_user_id, row.login, row.avatar_url,
                                   list(row.repository_ids))
    raise ApiError(401, "not_authenticated", "Sign in to continue")


def _pages(http: httpx.Client, url: str, key: str, headers: dict) -> list[dict]:
    items: list[dict] = []
    for page in range(1, MAX_PAGES + 1):
        response = http.get(url, params={"per_page": 100, "page": page}, headers=headers)
        response.raise_for_status()
        batch = response.json()[key]
        items.extend(batch)
        if len(batch) < 100:
            break
    return items


def _github_identity(code: str) -> tuple[dict, list[int]]:
    """Exchange the code, then read who the user is and which repositories they can reach."""
    settings = get_settings()
    with httpx.Client(timeout=15, transport=_transport) as http:
        reply = http.post(f"{GITHUB_WEB}/login/oauth/access_token",
                          headers={"Accept": "application/json"},
                          data={"client_id": settings.github_client_id,
                                "client_secret": settings.github_client_secret.get_secret_value(),
                                "code": code, "redirect_uri": _callback_url()})
        reply.raise_for_status()
        token = reply.json().get("access_token")
        if not token:
            raise ValueError("no access token")
        headers = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                   "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "pr-sentinel"}
        user = http.get(f"{GITHUB_API}/user", headers=headers)
        user.raise_for_status()
        repo_ids: set[int] = set()
        installs = _pages(http, f"{GITHUB_API}/user/installations", "installations", headers)
        for install in installs[:MAX_INSTALLATIONS]:
            repos = _pages(http, f"{GITHUB_API}/user/installations/{int(install['id'])}/repositories",
                           "repositories", headers)
            repo_ids.update(int(r["id"]) for r in repos)
    return user.json(), sorted(repo_ids)


@router.get("/auth/github/login", summary="Start GitHub sign-in", include_in_schema=False)
def login():
    settings = get_settings()
    if not settings.github_client_id or not settings.github_client_secret:
        return _to_login_page("not_configured")
    state = secrets.token_urlsafe(32)
    query = urlencode({"client_id": settings.github_client_id, "redirect_uri": _callback_url(),
                       "state": state})
    response = RedirectResponse(f"{GITHUB_WEB}/login/oauth/authorize?{query}", 302)
    response.set_cookie(STATE_COOKIE, state, max_age=600, httponly=True, samesite="lax",
                        secure=_secure(), path="/")
    return response


@router.get("/auth/github/callback", summary="Finish GitHub sign-in", include_in_schema=False)
def callback(request: Request, code: str | None = None, state: str | None = None,
             error: str | None = None):
    settings = get_settings()
    expected = request.cookies.get(STATE_COOKIE)
    if error:
        return _to_login_page("denied")
    if not (code and state and expected and hmac.compare_digest(state, expected)):
        return _to_login_page("state")
    if not settings.github_client_id or not settings.github_client_secret:
        return _to_login_page("not_configured")
    try:
        user, repo_ids = _github_identity(code)
        user_id, login_name = int(user["id"]), str(user["login"])[:100]
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        return _to_login_page("github")  # nothing from GitHub is logged: it may hold tokens

    avatar = user.get("avatar_url")
    avatar = avatar if isinstance(avatar, str) and avatar.startswith(AVATAR_PREFIX) else None
    token = secrets.token_urlsafe(32)
    now = datetime.now(timezone.utc)
    expires = now + timedelta(hours=settings.session_hours)
    with new_session() as db:
        db.execute(delete(DashboardSession).where(DashboardSession.expires_at < now))
        app_user = db.get(AppUser, user_id)
        if app_user:
            app_user.login = login_name
            app_user.avatar_url = avatar
            app_user.repository_ids = repo_ids
            app_user.last_seen_at = now
        else:
            db.add(AppUser(github_user_id=user_id, login=login_name, avatar_url=avatar,
                           repository_ids=repo_ids, first_seen_at=now, last_seen_at=now))
        db.add(DashboardSession(token_hash=_hash(token), github_user_id=user_id, login=login_name,
                                avatar_url=avatar, repository_ids=repo_ids, expires_at=expires))
        db.add(AuditEvent(event_type="dashboard.login",
                          details={"github_user_id": user_id, "login": login_name,
                                   "repositories": len(repo_ids)}))
        db.commit()
    response = RedirectResponse(settings.public_url.rstrip("/") + "/", 302)
    response.set_cookie(SESSION_COOKIE, token, max_age=settings.session_hours * 3600, httponly=True,
                        samesite="lax", secure=_secure(), path="/")
    response.delete_cookie(STATE_COOKIE, path="/")
    return response


@router.get("/auth/me", response_model=UserOut, summary="The signed-in user")
def me(request: Request):
    user = current_user(request)
    allowed = {int(x.strip()) for x in get_settings().admin_github_user_ids.split(",") if x.strip().isdigit()}
    return UserOut(login=user.login, avatar_url=user.avatar_url,
                   repository_count=len(user.repository_ids), is_admin=user.github_user_id in allowed)


@router.post("/auth/logout", status_code=204, summary="Sign out")
def logout(request: Request):
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        with new_session() as db:
            db.execute(delete(DashboardSession).where(DashboardSession.token_hash == _hash(token)))
            db.commit()
    response = Response(status_code=204)
    response.delete_cookie(SESSION_COOKIE, path="/")
    return response
