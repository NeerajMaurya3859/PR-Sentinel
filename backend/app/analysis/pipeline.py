"""Fetch -> parse -> scan -> review -> store, for one run."""
from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.analysis.ai_step import run_ai_review
from app.db.models import AnalysisRun, Finding, PullRequest, Repository, ScannerResult
from app.diff.collect import collect
from app.diff.symbols import changed_symbols
from app.risk.score import risk_level
from app.scanners.workspace import scan_files


def analyze(session: Session, run_id: int, client_factory, llm=None) -> None:
    run = session.get(AnalysisRun, run_id)
    pr = session.get(PullRequest, run.pull_request_id)
    repo = session.get(Repository, pr.repository_id)
    title = pr.title
    installation_id, repo_id, base, head = repo.installation_id, repo.id, run.base_sha, run.head_sha
    full_name = repo.full_name
    session.commit()  # do not hold a transaction open during network and scanner work

    with client_factory(installation_id, repo_id) as client:
        changes = collect(client, full_name, base, head)
    results = scan_files([(f.path, f.content) for f in changes.files])
    lines = {f.path: f.lines for f in changes.files}
    symbols = {f.path: changed_symbols(f.content, f.lines.touched)
               for f in changes.files if f.lines and f.path.endswith(".py")}
    ai_findings, ai_record = run_ai_review(llm, title, changes.files, results)

    # Replace earlier results in one transaction, so a retry never duplicates them.
    session.execute(delete(Finding).where(Finding.run_id == run_id))
    session.execute(delete(ScannerResult).where(ScannerResult.run_id == run_id))
    stored: list[Finding] = []
    for result in results:
        unique = set(result.findings)
        session.add(ScannerResult(run_id=run_id, scanner=result.scanner, status=result.status,
                                  finding_count=len(unique), error=result.error))
        for f in unique:
            changed = lines[f.file_path]
            written = [] if changed is None else sorted(
                changed.added.intersection(range(f.line, f.end_line + 1)))
            stored.append(Finding(
                run_id=run_id, source=f.source, rule_id=f.rule_id, severity=f.severity,
                file_path=f.file_path, line=f.line, end_line=f.end_line, message=f.message,
                in_diff=None if changed is None else bool(written),
                comment_line=written[0] if written else None))
    for a in ai_findings:
        stored.append(Finding(
            run_id=run_id, source="ai", rule_id=f"ai-{a.category}", severity=a.severity,
            file_path=a.file_path, line=a.line, end_line=a.line, message=a.title,
            in_diff=True, comment_line=a.line, confidence=a.confidence, evidence=a.evidence,
            impact=a.impact, suggestion=a.suggestion))
    session.add_all(stored)

    run = session.get(AnalysisRun, run_id)
    failed = [r for r in results if r.status != "ok"]
    run.status = ("failed" if len(failed) == len(results) and changes.files
                  else "partial" if failed or changes.incomplete or ai_record["status"] == "failed"
                  or ai_record.get("omitted_files") else "completed")
    run.summary = {"files_scanned": [f.path for f in changes.files],
                   "skipped": changes.skipped,
                   "ai": ai_record,
                   "changed_symbols": {k: v for k, v in symbols.items() if v}}
    run.risk_level = risk_level(stored, complete=run.status == "completed")
    run.publish_status, run.publish_error = "pending", None
