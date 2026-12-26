import os
import shutil
import subprocess
from dataclasses import dataclass, field


@dataclass(frozen=True)
class ScannerFinding:
    source: str
    rule_id: str
    severity: str  # high | medium | low
    file_path: str
    line: int
    end_line: int
    message: str


@dataclass
class ScanResult:
    scanner: str
    status: str  # ok | failed | timeout | unavailable
    findings: list[ScannerFinding] = field(default_factory=list)
    error: str | None = None


def run_tool(command: list[str], cwd: str, timeout: int) -> subprocess.CompletedProcess:
    """Run a scanner with no shell and none of our secrets in its environment."""
    environment = {"PATH": os.environ.get("PATH", ""), "HOME": cwd, "LANG": "C.UTF-8",
                   "SEMGREP_SEND_METRICS": "off", "SEMGREP_ENABLE_VERSION_CHECK": "0"}
    return subprocess.run(command, cwd=cwd, env=environment, capture_output=True,
                          timeout=timeout, check=False)


def guarded(scanner: str, binary: str, scan) -> ScanResult:
    """A broken scanner is reported, never allowed to lose the other scanner's findings."""
    if not shutil.which(binary):
        return ScanResult(scanner, "unavailable", error=f"{binary} is not installed")
    try:
        return ScanResult(scanner, "ok", scan(shutil.which(binary)))
    except subprocess.TimeoutExpired:
        return ScanResult(scanner, "timeout", error="scanner took too long")
    except Exception as exc:  # message only holds the type, never scanner output
        return ScanResult(scanner, "failed", error=type(exc).__name__)
