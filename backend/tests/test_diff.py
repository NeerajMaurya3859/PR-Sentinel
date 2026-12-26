from app.diff.collect import MAX_FILE_BYTES, collect, safe_path
from app.diff.patch import parse_patch
from app.diff.symbols import changed_symbols
from app.github.client import TooLarge

SHA = "d" * 40


def test_added_and_removed_lines():
    patch = "@@ -1,3 +1,3 @@\n a\n-b\n+B\n c\n@@ -10,2 +10,3 @@ def f():\n x\n+y\n z"
    changes = parse_patch(patch)
    assert changes.added == {2, 11}
    assert changes.touched == {2, 11}


def test_header_like_content_and_missing_newline():
    changes = parse_patch("@@ -0,0 +1,2 @@\n+++i\n+@@ -1 +1 @@\n\\ No newline at end of file")
    assert changes.added == {1, 2}


def test_pure_deletion_has_a_position_but_no_added_line():
    changes = parse_patch("@@ -1,3 +1,2 @@\n a\n-b\n c")
    assert changes.added == set() and changes.touched == {2}


def test_innermost_changed_symbol():
    source = b"class A:\n    @dec\n    def f(self):\n        return 1\n\ndef g():\n    pass\n"
    assert changed_symbols(source, frozenset({4})) == ["A.f"]
    assert changed_symbols(source, frozenset({2, 7})) == ["A.f", "g"]
    assert changed_symbols(b"def broken(:", frozenset({1})) == []


class FakeClient:
    def __init__(self, entries, blobs=None):
        self.entries, self.blobs = entries, blobs or {}

    def compare_files(self, *_):
        return self.entries

    def blob(self, _, sha, limit):
        content = self.blobs.get(sha, b"x = 1\n")
        if len(content) > limit:
            raise TooLarge(sha)
        return content


def entry(name, status="modified", changes=1, sha=SHA, patch="@@ -1 +1 @@\n-a\n+x = 1"):
    return {"filename": name, "status": status, "changes": changes, "sha": sha, "patch": patch}


def test_deleted_renamed_binary_large_and_unsafe_files():
    client = FakeClient(
        [entry("gone.py", "removed"), entry("moved.py", "renamed", changes=0),
         entry("edited.py", "renamed"), entry("logo.png", changes=0, sha="e" * 40, patch=None),
         entry("huge.py", sha="f" * 40), entry("../escape.py")],
        {"e" * 40: b"\x89PNG\0", "f" * 40: b"a" * (MAX_FILE_BYTES + 1)})
    result = collect(client, "me/demo", "a" * 40, "b" * 40)
    assert [f.path for f in result.files] == ["edited.py"]
    assert {s["path"]: s["reason"] for s in result.skipped} == {
        "gone.py": "deleted", "moved.py": "moved_without_changes", "logo.png": "binary",
        "huge.py": "size_limit", "../escape.py": "unsafe_path"}
    assert result.incomplete


def test_file_count_is_bounded(monkeypatch):
    monkeypatch.setattr("app.diff.collect.MAX_FILES", 2)
    result = collect(FakeClient([entry(f"{i}.py") for i in range(4)]), "me/demo", "a" * 40, "b" * 40)
    assert len(result.files) == 2 and result.incomplete


def test_unsafe_paths():
    for path in ["/etc/passwd", "a/../../b", "a//b", "a\\b", "x\0"]:
        assert not safe_path(path)
    assert safe_path("src/.env")
