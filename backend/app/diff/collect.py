"""Download the changed files within fixed limits, and say why anything was left out."""
import re
from dataclasses import dataclass, field

from app.diff.patch import LineChanges, parse_patch
from app.github.client import COMPARE_FILE_LIMIT, GitHubError, GitHubUnavailable, TooLarge

MAX_FILES = 100
MAX_FILE_BYTES = 500_000
MAX_TOTAL_BYTES = 5_000_000
BLOB_SHA = re.compile(r"^[0-9a-f]{40}$")
# Reasons that mean part of the PR was not checked.
INCOMPLETE = {"file_limit", "size_limit", "fetch_failed", "unsafe_path", "comparison_truncated"}


@dataclass
class ChangedFile:
    path: str
    status: str
    content: bytes
    lines: LineChanges | None  # None: GitHub sent no patch, so changed lines are unknown


@dataclass
class Collection:
    files: list[ChangedFile] = field(default_factory=list)
    skipped: list[dict] = field(default_factory=list)

    def skip(self, path: str, reason: str) -> None:
        self.skipped.append({"path": path, "reason": reason})

    @property
    def incomplete(self) -> bool:
        return any(s["reason"] in INCOMPLETE for s in self.skipped)


def safe_path(path: str) -> bool:
    parts = path.split("/")
    return ("\0" not in path and "\\" not in path and len(path) <= 300
            and all(p not in ("", ".", "..") and len(p.encode()) <= 200 for p in parts))


def collect(client, repo: str, base_sha: str, head_sha: str) -> Collection:
    result = Collection()
    entries = client.compare_files(repo, base_sha, head_sha)
    if len(entries) >= COMPARE_FILE_LIMIT:
        result.skip("(more files)", "comparison_truncated")
    total = 0
    for entry in entries:
        path, status, patch = entry["filename"], entry["status"], entry.get("patch")
        if status == "removed":
            result.skip(path, "deleted")
        elif status in ("renamed", "copied") and not entry.get("changes"):
            result.skip(path, "moved_without_changes")
        elif not safe_path(path):
            result.skip(path, "unsafe_path")
        elif len(result.files) >= MAX_FILES:
            result.skip(path, "file_limit")
        elif not BLOB_SHA.match(entry.get("sha") or ""):
            result.skip(path, "fetch_failed")
        else:
            try:
                content = client.blob(repo, entry["sha"], MAX_FILE_BYTES)
            except GitHubUnavailable:
                raise  # retry the whole run
            except TooLarge:
                result.skip(path, "size_limit")
                continue
            except GitHubError:
                result.skip(path, "fetch_failed")
                continue
            if b"\0" in content:
                result.skip(path, "binary")
            elif total + len(content) > MAX_TOTAL_BYTES:
                result.skip(path, "size_limit")
            else:
                total += len(content)
                if patch:
                    lines = parse_patch(patch)
                elif status == "added":
                    every = frozenset(range(1, len(content.splitlines()) + 1))
                    lines = LineChanges(every, every)
                else:
                    lines = None
                result.files.append(ChangedFile(path, status, content, lines))
    return result
