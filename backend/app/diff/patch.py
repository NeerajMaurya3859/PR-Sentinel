"""Read the unified diff that GitHub returns for one file."""
import re
from dataclasses import dataclass

HUNK = re.compile(r"^@@ -\d+(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


@dataclass(frozen=True)
class LineChanges:
    added: frozenset[int]    # line numbers in the new file that the PR wrote
    touched: frozenset[int]  # added lines, plus the positions where lines were removed


def parse_patch(patch: str) -> LineChanges:
    added: set[int] = set()
    touched: set[int] = set()
    old_left = new_left = line = 0
    for text in patch.split("\n"):
        if old_left <= 0 and new_left <= 0:
            header = HUNK.match(text)
            if header:
                old_left = int(header[1] or 1)
                new_left = int(header[3] or 1)
                line = int(header[2])
            continue
        # Inside a hunk the first character decides, so "+++x" is an added line, not a header.
        if text.startswith("+"):
            added.add(line)
            touched.add(line)
            line += 1
            new_left -= 1
        elif text.startswith("-"):
            touched.add(max(line, 1))
            old_left -= 1
        elif not text.startswith("\\"):  # "\ No newline at end of file"
            line += 1
            old_left -= 1
            new_left -= 1
    return LineChanges(frozenset(added), frozenset(touched))
