"""Risk level from fixed rules. The same findings always give the same level."""

LEVELS = ("unknown", "none", "low", "medium", "high", "critical")


def relevant(findings):
    """Findings on lines this PR wrote, or where we could not tell (in_diff is None)."""
    return [f for f in findings if f.in_diff is not False]


def weight(finding) -> str:
    """A model's suspicion counts for less than it claims unless it is confident."""
    if finding.source != "ai":
        return finding.severity
    if finding.confidence == "low":
        return "low"
    if finding.severity == "high" and finding.confidence != "high":
        return "medium"
    return finding.severity


def risk_level(findings, complete: bool) -> str:
    counted = relevant(findings)
    severities = [weight(f) for f in counted]
    # Several unsure suggestions must not add up to "high".
    firm_mediums = sum(1 for f in counted if weight(f) == "medium"
                       and (f.source != "ai" or f.confidence == "high"))
    if any(f.source == "gitleaks" for f in counted):
        return "critical"  # an exposed secret must be rotated, whatever else is true
    if "high" in severities or firm_mediums >= 3:
        return "high"
    if "medium" in severities:
        return "medium"
    if "low" in severities:
        return "low"
    # Never report "none" when part of the PR was not checked.
    return "none" if complete else "unknown"
