"""Webhook to stored finding, with GitHub mocked at the HTTP layer and real scanners."""
import shutil

import httpx
import pytest
from sqlalchemy import select

from app.db.models import AnalysisRun, Finding, ScannerResult
from app.db.session import new_session
from app.github.client import GitHubClient
from app.worker.tasks import process_analysis

pytestmark = pytest.mark.skipif(
    not (shutil.which("semgrep") and shutil.which("gitleaks")), reason="scanners not installed")

SOURCE = b"import yaml\n\ndef load(text):\n    return yaml.load(text)\n\neval(input())\n"
PATCH = "@@ -3,2 +3,2 @@\n def load(text):\n-    return None\n+    return yaml.load(text)"


def github(request):
    if "/compare/" in request.url.path:
        return httpx.Response(200, json={"files": [{
            "filename": "cfg.py", "status": "modified", "changes": 2, "sha": "c" * 40, "patch": PATCH}]})
    return httpx.Response(200, content=SOURCE)


def test_findings_are_stored_once_and_marked_in_diff(send, queued, publish_queue, monkeypatch):
    monkeypatch.setattr("app.worker.tasks.github_client",
                        lambda *_: GitHubClient("t", httpx.MockTransport(github)))
    send()
    process_analysis(queued[0])
    with new_session() as session:
        session.get(AnalysisRun, queued[0]).status = "queued"  # force a second pass
        session.commit()
    process_analysis(queued[0])

    with new_session() as session:
        run = session.get(AnalysisRun, queued[0])
        assert run.status == "completed"
        assert (run.risk_level, run.publish_status) == ("high", "pending")
        assert publish_queue == [run.id, run.id]
        assert run.summary["changed_symbols"] == {"cfg.py": ["load"]}
        findings = session.scalars(select(Finding).order_by(Finding.line)).all()
        assert [(f.rule_id, f.line, f.in_diff) for f in findings] == [
            ("py-unsafe-yaml", 4, True), ("py-eval-exec", 6, False)]
        assert [f.comment_line for f in findings] == [4, None]
        assert len(session.scalars(select(ScannerResult)).all()) == 2
