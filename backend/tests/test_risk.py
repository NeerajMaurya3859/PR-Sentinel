from types import SimpleNamespace

import pytest

from app.publish import report
from app.risk.score import risk_level


def f(severity="high", source="semgrep", in_diff=True, confidence=None):
    return SimpleNamespace(severity=severity, source=source, in_diff=in_diff, confidence=confidence)


@pytest.mark.parametrize("findings,complete,expected", [
    ([], True, "none"),
    ([], False, "unknown"),
    ([f("low")], True, "low"),
    ([f("medium")] * 2, True, "medium"),
    ([f("medium")] * 3, True, "high"),
    ([f("high")], False, "high"),
    ([f("high", "gitleaks")], True, "critical"),
    ([f("high", "gitleaks", in_diff=False)], True, "none"),
    ([f("high", in_diff=None)], True, "high"),
    ([f("high", "ai", confidence="low")], True, "low"),
    ([f("high", "ai", confidence="medium")], True, "medium"),
    ([f("high", "ai", confidence="high")], True, "high"),
    ([f("medium", "ai", confidence="medium")] * 5, True, "medium"),
])
def test_risk_rules(findings, complete, expected):
    assert risk_level(findings, complete) == expected


def test_untrusted_names_cannot_inject_markdown_or_mentions():
    assert report.code("a`b\n@team") == "`a'b @team`"
    assert "<img" not in report.plain("<img src=x> @team [x](y)")
    assert "@team" not in report.plain("@team")
    link = report.permalink("me/demo", "a" * 40, "a b/(x)#.py", 3)
    assert link.endswith("/a%20b/%28x%29%23.py#L3")


@pytest.mark.parametrize("name", ["me/..", "me/x/y", "me/x?y=1", "../x"])
def test_repository_name_is_validated(name):
    from pydantic import ValidationError

    from app.github.events import RepositoryData
    with pytest.raises(ValidationError):
        RepositoryData(id=1, full_name=name, private=True)


def test_model_text_cannot_add_links():
    text = report.plain("see http://evil.test and www.evil.test")
    assert "://" not in text and "www." not in text
