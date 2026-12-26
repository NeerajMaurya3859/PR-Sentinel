import json
import os
from pathlib import Path

from app.scanners.base import ScannerFinding, ScanResult, guarded, run_tool

RULES = Path(__file__).parent / "rules" / "python.yml"
SEVERITY = {"ERROR": "high", "WARNING": "medium", "INFO": "low"}

def scan(workspace: str, scratch: str, names: dict[str, str]) -> ScanResult:
    def _scan(binary: str) -> list[ScannerFinding]:
        done = run_tool(
            [binary, "scan", "--config", str(RULES), "--json", "--metrics=off",
             "--disable-version-check", "--disable-nosem",  # "# nosemgrep" must not hide findings
             "--no-git-ignore", "--timeout", "10", "."],
            cwd=workspace, timeout=120)
        if done.returncode not in (0, 1):
            raise RuntimeError("semgrep failed")
        findings = []
        for result in json.loads(done.stdout)["results"]:
            written = os.path.normpath(result["path"])
            findings.append(ScannerFinding(
                source="semgrep",
                rule_id=result["check_id"].rsplit(".", 1)[-1],
                severity=SEVERITY.get(result["extra"]["severity"], "low"),
                file_path=names[written],
                line=result["start"]["line"],
                end_line=result["end"]["line"],
                message=result["extra"]["message"][:500]))
        return findings

    return guarded("semgrep", "semgrep", _scan)
