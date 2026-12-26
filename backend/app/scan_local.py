"""Try the scanners on a folder of your own, without GitHub.

Usage: python -m app.scan_local path/to/folder
"""
import sys
from pathlib import Path

from app.scanners.workspace import scan_files

if __name__ == "__main__":
    root = Path(sys.argv[1])
    files = [(p.relative_to(root).as_posix(), p.read_bytes()) for p in sorted(root.rglob("*"))
             if p.is_file() and not p.is_symlink() and ".git" not in p.parts
             and p.stat().st_size <= 500_000]
    for result in scan_files(files):
        print(f"{result.scanner}: {result.status} ({len(result.findings)} findings) {result.error or ''}")
        for f in sorted(result.findings, key=lambda f: (f.file_path, f.line)):
            print(f"  {f.severity:6} {f.file_path}:{f.line}  {f.rule_id}")
