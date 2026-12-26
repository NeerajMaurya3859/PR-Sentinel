"""Write changed files into a throwaway folder, scan them, delete the folder."""
import os
import tempfile

from app.scanners import gitleaks, semgrep
from app.scanners.base import ScanResult

# A pull request must not be able to configure the tools that are checking it.
CONTROL_FILES = {".gitleaks.toml", ".gitleaksignore", ".semgrepignore", ".semgrepconfig",
                 ".semgrep.yml", ".gitignore"}


def scan_files(files: list[tuple[str, bytes]]) -> list[ScanResult]:
    with tempfile.TemporaryDirectory() as root:
        workspace, scratch = os.path.join(root, "files"), os.path.join(root, "scratch")
        os.makedirs(workspace)
        os.makedirs(scratch)
        names: dict[str, str] = {}  # path on disk -> path in the repository
        for index, (path, content) in enumerate(files):
            directory, base = os.path.split(path)
            if base.lower() in CONTROL_FILES:
                base = f"scanned-{index}-{base.lstrip('.')}"  # still scanned, under a harmless name
            written = os.path.join(directory, base)
            target = os.path.join(workspace, written)
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with open(target, "xb") as handle:  # always a new regular file, never a link
                handle.write(content)
            names[os.path.normpath(written)] = path
        # Semgrep skips folders such as tests/ by default; an empty ignore file turns that off.
        open(os.path.join(workspace, ".semgrepignore"), "w").close()
        return [semgrep.scan(workspace, scratch, names), gitleaks.scan(workspace, scratch, names)]
