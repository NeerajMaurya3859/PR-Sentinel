"""The few GitHub REST calls we need, authenticated as a GitHub App installation."""
import base64
import time

import httpx
import jwt

API = "https://api.github.com"
COMPARE_FILE_LIMIT = 300  # GitHub returns at most this many files from a comparison


ANALYSIS_PERMISSIONS = {"contents": "read", "pull_requests": "read"}
PUBLISH_PERMISSIONS = {"pull_requests": "write", "checks": "write"}
MAX_PAGES = 10


class GitHubError(Exception):
    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status


class GitHubUnavailable(GitHubError):
    """Worth retrying later. retry_after is in seconds."""

    def __init__(self, message: str, retry_after: int = 60):
        super().__init__(message)
        self.retry_after = retry_after


class TooLarge(GitHubError):
    pass


def app_jwt(app_id: str, private_key_b64: str) -> str:
    now = int(time.time())
    key = base64.b64decode(private_key_b64)
    # iat is backdated to tolerate clock drift; GitHub allows at most 10 minutes.
    return jwt.encode({"iat": now - 60, "exp": now + 540, "iss": app_id}, key, algorithm="RS256")


def _check(response: httpx.Response) -> None:
    if response.status_code < 400:
        return
    headers = response.headers
    exhausted = headers.get("x-ratelimit-remaining") == "0"
    if response.status_code == 429 or (
            response.status_code == 403 and (exhausted or "retry-after" in headers)):
        if "retry-after" in headers:
            wait = int(headers["retry-after"])
        elif exhausted:
            wait = int(headers.get("x-ratelimit-reset", 0)) - int(time.time())
        else:
            wait = 60
        raise GitHubUnavailable("rate limited", min(max(wait, 1), 3600))
    if response.status_code >= 500:
        raise GitHubUnavailable(f"GitHub returned {response.status_code}")
    # The body is left out on purpose: it can echo request details into logs.
    raise GitHubError(f"GitHub returned {response.status_code} for {response.request.url.path}",
                      response.status_code)


class GitHubClient:
    def __init__(self, token: str, transport: httpx.BaseTransport | None = None):
        self._http = httpx.Client(
            base_url=API, transport=transport, timeout=20,
            headers={"Authorization": f"Bearer {token}",
                     "Accept": "application/vnd.github+json",
                     "X-GitHub-Api-Version": "2022-11-28",
                     "User-Agent": "pr-sentinel"})

    @classmethod
    def for_installation(cls, app_id: str, private_key_b64: str, installation_id: int,
                         repository_id: int, permissions: dict,
                         transport: httpx.BaseTransport | None = None):
        """Mint a short-lived token limited to one repository and the permissions asked for."""
        with cls(app_jwt(app_id, private_key_b64), transport) as app:
            response = app._send("POST", f"/app/installations/{installation_id}/access_tokens",
                                 json={"repository_ids": [repository_id],
                                       "permissions": permissions})
        return cls(response.json()["token"], transport)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self._http.close()

    def _send(self, method: str, url: str, **kwargs) -> httpx.Response:
        try:
            response = self._http.request(method, url, **kwargs)
        except httpx.TransportError as exc:
            raise GitHubUnavailable(f"network error: {type(exc).__name__}") from exc
        _check(response)
        return response

    def compare_files(self, repo: str, base_sha: str, head_sha: str) -> list[dict]:
        """Files changed between the two commits stored on the run, not the PR's latest state."""
        response = self._send("GET", f"/repos/{repo}/compare/{base_sha}...{head_sha}",
                              params={"per_page": 1})  # limits commits listed, not files
        return response.json().get("files", [])

    def blob(self, repo: str, sha: str, max_bytes: int) -> bytes:
        """Fetch file content by its hash, so repository file names never go into a URL."""
        data = bytearray()
        try:
            with self._http.stream("GET", f"/repos/{repo}/git/blobs/{sha}",
                                   headers={"Accept": "application/vnd.github.raw+json"}) as response:
                if response.status_code >= 400:
                    response.read()
                    _check(response)
                for chunk in response.iter_bytes():
                    data.extend(chunk)
                    if len(data) > max_bytes:
                        raise TooLarge(sha)
        except httpx.TransportError as exc:
            raise GitHubUnavailable(f"network error: {type(exc).__name__}") from exc
        return bytes(data)

    def _pages(self, url: str) -> list[dict]:
        items: list[dict] = []
        for page in range(1, MAX_PAGES + 1):
            batch = self._send("GET", url, params={"per_page": 100, "page": page}).json()
            items.extend(batch)
            if len(batch) < 100:
                break
        return items

    def head_sha(self, repo: str, number: int) -> str:
        return self._send("GET", f"/repos/{repo}/pulls/{number}").json()["head"]["sha"]

    def reviews(self, repo: str, number: int) -> list[dict]:
        return self._pages(f"/repos/{repo}/pulls/{number}/reviews")

    def review_comments(self, repo: str, number: int) -> list[dict]:
        return self._pages(f"/repos/{repo}/pulls/{number}/comments")

    def create_review(self, repo: str, number: int, body: dict) -> int:
        return self._send("POST", f"/repos/{repo}/pulls/{number}/reviews", json=body).json()["id"]

    def check_runs(self, repo: str, sha: str, name: str) -> list[dict]:
        response = self._send("GET", f"/repos/{repo}/commits/{sha}/check-runs",
                              params={"check_name": name, "per_page": 100, "filter": "all"})
        return response.json()["check_runs"]

    def create_check_run(self, repo: str, body: dict) -> int:
        return self._send("POST", f"/repos/{repo}/check-runs", json=body).json()["id"]

    def update_check_run(self, repo: str, check_id: int, body: dict) -> int:
        return self._send("PATCH", f"/repos/{repo}/check-runs/{check_id}", json=body).json()["id"]
