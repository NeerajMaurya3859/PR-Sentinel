"""These run the real Semgrep and Gitleaks binaries."""
import random
import shutil
import string

import pytest

from app.scanners.base import guarded
from app.scanners.workspace import scan_files

pytestmark = pytest.mark.skipif(
    not (shutil.which("semgrep") and shutil.which("gitleaks")), reason="scanners not installed")


def fake_token() -> str:
    # Built at runtime so no secret-shaped string is committed to this repository.
    random.seed(7)
    return "ghp_" + "".join(random.choice(string.ascii_letters + string.digits) for _ in range(36))


def by_name(results):
    return {r.scanner: r for r in results}


def test_secret_found_on_correct_line_and_never_returned():
    token = fake_token()
    results = scan_files([("app/settings.py", f'A = 1\nB = 2\nTOKEN = "{token}"\n'.encode())])
    leaks = by_name(results)["gitleaks"]
    assert leaks.status == "ok"
    assert [(f.file_path, f.line) for f in leaks.findings] == [("app/settings.py", 3)]
    assert token not in repr(results)


def test_semgrep_finding_is_normalized_even_under_tests_folder():
    code = b"import subprocess\n\ndef run(cmd):\n    subprocess.run(cmd, shell=True)\n"
    result = by_name(scan_files([("tests/helpers.py", code)]))["semgrep"]
    assert result.status == "ok"
    assert [(f.rule_id, f.severity, f.file_path, f.line) for f in result.findings] == [
        ("py-subprocess-shell", "high", "tests/helpers.py", 4)]


def test_pull_request_cannot_silence_scanners():
    token = fake_token()
    results = by_name(scan_files([
        ("a.py", f'TOKEN = "{token}"  # gitleaks:allow\neval(input())  # nosemgrep\n'.encode()),
        (".gitleaks.toml", b"[allowlist]\npaths = ['.*']\n"),
        (".gitleaksignore", b"a.py:github-pat:1\n"),
        (".semgrepignore", b"*\n"),
    ]))
    assert len(results["gitleaks"].findings) == 1
    assert [f.rule_id for f in results["semgrep"].findings] == ["py-eval-exec"]


def test_missing_and_crashing_scanners_are_reported():
    assert guarded("x", "no-such-binary", lambda _: []).status == "unavailable"

    def crash(_):
        raise ValueError("secret text")

    result = guarded("x", "sh", crash)
    assert result.status == "failed" and "secret" not in result.error
