"""Scanners and a fake model together, from webhook to stored findings."""
import json
import random
import shutil
import string

import httpx
import pytest
from sentinel_ai import LLMClient
from sqlalchemy import select

from app.db.models import AnalysisRun, Finding
from app.db.session import new_session
from app.github.client import GitHubClient
from app.publish import report
from app.scanners.base import ScanResult
from app.worker.tasks import process_analysis

pytestmark = pytest.mark.skipif(
    not (shutil.which("semgrep") and shutil.which("gitleaks")), reason="scanners not installed")

# Built at runtime so no secret-shaped string is committed. Gitleaks ignores repetitive fakes.
TOKEN = "ghp_" + "".join(random.Random(7).choices(string.ascii_letters + string.digits, k=36))
SOURCE = f'''def withdraw(balance, amount):
    token = "{TOKEN}"
    return balance - amount
'''.encode()


def github(request):
    if "/compare/" in request.url.path:
        return httpx.Response(200, json={"files": [
            {"filename": "bank.py", "status": "added", "changes": 3, "sha": "c" * 40}]})
    return httpx.Response(200, content=SOURCE)


@pytest.fixture
def run_with_model(send, queued, monkeypatch):
    prompts: list[str] = []

    def run(status=200):
        def model(request):
            prompts.append(request.content.decode())
            answer = {"findings": [{
                "title": "Overdraft allowed", "category": "logic", "severity": "high",
                "confidence": "medium", "file_path": "bank.py", "line": 3,
                "evidence": "balance - amount", "impact": "Negative balance",
                "suggestion": "Check the amount"}]}
            return httpx.Response(status, json={"choices": [
                {"message": {"content": json.dumps(answer)}}]})

        monkeypatch.setattr("app.worker.tasks.github_client",
                            lambda *_: GitHubClient("t", httpx.MockTransport(github)))
        monkeypatch.setattr("app.worker.tasks.llm_client", lambda: LLMClient(
            "http://llm.local/v1", "fake", transport=httpx.MockTransport(model),
            sleep=lambda _: None))
        send()
        process_analysis(queued[0])
        with new_session() as session:
            findings = session.scalars(select(Finding).order_by(Finding.line)).all()
            return session.get(AnalysisRun, queued[0]), findings, prompts

    return run


def test_ai_finding_is_stored_apart_and_secret_is_not_sent(run_with_model):
    run, findings, prompts = run_with_model()
    assert [(f.source, f.line) for f in findings] == [("gitleaks", 2), ("ai", 3)]
    assert run.summary["ai"]["status"] == "ok" and run.status == "completed"
    assert len(prompts) == 1 and TOKEN not in prompts[0] and "[REDACTED]" in prompts[0]
    text = report.summary(run, "me/demo", findings, [])
    assert "AI suspicion, medium confidence, not confirmed" in text
    assert "Suggestion: Check the amount" in report.inline_comment(findings[1])


def test_model_outage_keeps_scanner_findings(run_with_model):
    run, findings, _ = run_with_model(status=503)
    assert [f.source for f in findings] == ["gitleaks"]
    assert run.summary["ai"]["status"] == "failed"
    assert (run.status, run.risk_level, run.publish_status) == ("partial", "critical", "pending")


def test_no_code_is_sent_if_secret_scan_failed(run_with_model, monkeypatch):
    monkeypatch.setattr("app.analysis.pipeline.scan_files",
                        lambda _: [ScanResult("gitleaks", "timeout")])
    run, _, prompts = run_with_model()
    assert prompts == [] and run.summary["ai"]["status"] == "skipped"
