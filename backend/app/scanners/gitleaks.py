import json
import os

from app.scanners.base import ScannerFinding, ScanResult, guarded, run_tool


def scan(workspace: str, scratch: str, names: dict[str, str]) -> ScanResult:
    def _scan(binary: str) -> list[ScannerFinding]:
        report = os.path.join(scratch, "gitleaks.json")
        done = run_tool(
            [binary, "dir", ".", "--report-format", "json", "--report-path", report,
             "--redact=100",              # the secret itself is never written anywhere
             "--ignore-gitleaks-allow",   # "gitleaks:allow" comments must not hide findings
             "--exit-code", "0", "--no-banner"],
            cwd=workspace, timeout=60)
        if done.returncode != 0:
            raise RuntimeError("gitleaks failed")
        with open(report) as handle:
            results = json.load(handle)
        findings = []
        for item in results:
            written = os.path.normpath(item["File"])
            findings.append(ScannerFinding(
                source="gitleaks",
                rule_id=item["RuleID"],
                severity="high",
                file_path=names[written],
                line=item["StartLine"],
                end_line=item["EndLine"],
                # Only the rule description: "Match" and "Secret" are deliberately dropped.
                message=item["Description"][:500]))
        return findings

    return guarded("gitleaks", "gitleaks", _scan)
