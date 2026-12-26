"""Run the optional LLM review. A failure here never loses scanner results."""
import logging

from celery.exceptions import SoftTimeLimitExceeded
from sentinel_ai import LLMError, ReviewFile, ReviewRequest, ScannerNote, review

from app.config import get_settings

log = logging.getLogger(__name__)


def _request(title: str, files, scanner_findings) -> ReviewRequest:
    secret_lines: dict[str, set[int]] = {}
    for f in scanner_findings:
        if f.source == "gitleaks":
            secret_lines.setdefault(f.file_path, set()).update(range(f.line, f.end_line + 1))
    selected = [
        ReviewFile(f.path, f.content.decode("utf-8", "replace"), f.lines.added,
                   frozenset(secret_lines.get(f.path, ())))
        for f in files if f.path.endswith(".py") and f.lines and f.lines.added]
    notes = [ScannerNote(f.file_path, f.line, f.rule_id) for f in scanner_findings]
    return ReviewRequest(title, selected, notes)


def run_ai_review(client, title: str, files, scan_results) -> tuple[list, dict]:
    """Return (AI findings, record of what happened)."""
    if client is None:
        return [], {"status": "disabled"}
    # Without a successful secret scan we cannot redact, so no code leaves the server.
    if not any(r.scanner == "gitleaks" and r.status == "ok" for r in scan_results):
        return [], {"status": "skipped", "reason": "secret scan did not finish"}
    record = {"status": "failed", "model": client.model}
    try:
        found = [f for r in scan_results for f in r.findings]
        result = review(client, _request(title, files, found))
    except SoftTimeLimitExceeded:
        raise
    except LLMError as exc:
        return [], {**record, "reason": str(exc)[:200]}
    except Exception as exc:
        log.exception("AI review crashed")
        return [], {**record, "reason": type(exc).__name__}

    settings = get_settings()
    cost = None
    if (settings.llm_input_usd_per_mtok is not None
            and settings.llm_output_usd_per_mtok is not None):
        cost = round((result.tokens_in * settings.llm_input_usd_per_mtok
                      + result.tokens_out * settings.llm_output_usd_per_mtok) / 1_000_000, 6)
    return result.findings, {
        "status": "ok", "model": client.model, "tokens_in": result.tokens_in,
        "tokens_out": result.tokens_out, "latency_ms": result.latency_ms, "cost_usd": cost,
        "rejected": result.rejected, "omitted_files": result.omitted_files}
