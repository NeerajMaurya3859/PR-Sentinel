"""Post one check run and, if there are findings, one review. Safe to run again."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import AnalysisRun, Finding, PullRequest, Repository, ScannerResult
from app.github.client import GitHubClient, GitHubError
from app.publish import report
from app.risk.score import relevant

CHECK_NAME = "PR Sentinel"
MAX_INLINE = 20


def _by_bot(item: dict) -> bool:
    # A person could paste our marker to suppress comments, so only bot authors count.
    return (item.get("user") or {}).get("type") == "Bot"


def _check_run(client: GitHubClient, repo: str, run: AnalysisRun, text: str) -> int:
    body = {
        "name": CHECK_NAME, "external_id": str(run.id), "status": "completed",
        # Advisory only: "neutral" informs without failing the build.
        "conclusion": "success" if run.risk_level in ("none", "low") else "neutral",
        "output": {"title": f"Risk: {run.risk_level}", "summary": text},
    }
    existing = client.check_runs(repo, run.head_sha, CHECK_NAME)
    for check in existing:
        if check.get("external_id") == str(run.id):
            return client.update_check_run(repo, check["id"], body)
    return client.create_check_run(repo, {**body, "head_sha": run.head_sha})


def _review(client: GitHubClient, repo: str, number: int, run: AnalysisRun,
            findings: list[Finding], text: str) -> int | None:
    marker = report.review_marker(run.id)
    for review in client.reviews(repo, number):
        if _by_bot(review) and marker in (review.get("body") or ""):
            return review["id"]  # posted before a crash or timeout

    # "line" is null for comments that later commits made outdated.
    already = {(c["path"], c.get("line"), c["body"].rsplit("\n", 1)[-1])
               for c in client.review_comments(repo, number) if _by_bot(c)}
    comments = []
    for f in report.sort_findings(relevant(findings)):
        key = (f.file_path, f.comment_line, report.comment_marker(f.rule_id))
        if f.comment_line and key not in already and len(comments) < MAX_INLINE:
            already.add(key)
            comments.append({"path": f.file_path, "line": f.comment_line, "side": "RIGHT",
                             "body": report.inline_comment(f)})
    payload = {"commit_id": run.head_sha, "event": "COMMENT", "body": f"{text}\n\n{marker}",
               "comments": comments}
    try:
        return client.create_review(repo, number, payload)
    except GitHubError as exc:
        if exc.status != 422 or not comments:
            raise
        # GitHub rejects the whole review if one line is not in its diff.
        return client.create_review(repo, number, {**payload, "comments": []})


def publish(session: Session, run_id: int, client_factory) -> None:
    # The row lock is held while posting, so two workers cannot post the same review.
    run = session.scalars(select(AnalysisRun).where(AnalysisRun.id == run_id).with_for_update()).one()
    if run.publish_status != "pending":
        return
    pr = session.get(PullRequest, run.pull_request_id)
    repo = session.get(Repository, pr.repository_id)
    findings = session.scalars(select(Finding).where(Finding.run_id == run_id)).all()
    scanners = session.scalars(select(ScannerResult).where(ScannerResult.run_id == run_id)).all()
    text = report.summary(run, repo.full_name, findings, scanners)

    with client_factory(repo.installation_id, repo.id) as client:
        run.check_run_id = _check_run(client, repo.full_name, run, text)
        # Skip comments if the PR has moved on: the newer commit gets its own review.
        if relevant(findings) and client.head_sha(repo.full_name, pr.number) == run.head_sha:
            run.review_id = _review(client, repo.full_name, pr.number, run, findings, text)
    run.publish_status, run.publish_error = "published", None
    session.commit()
