"""Build the text we post. File names and symbols come from the PR, so they are untrusted."""
from urllib.parse import quote

from app.risk.score import relevant

ORDER = {"high": 0, "medium": 1, "low": 2}
MAX_LISTED = 50


def code(text: str) -> str:
    """Inside a code span GitHub renders no links, HTML or @mentions."""
    clean = "".join(c if c.isprintable() else " " for c in text).replace("`", "'")
    return f"`{clean}`"


def plain(text: str) -> str:
    """For rule messages: ours and the scanners', escaped anyway."""
    clean = " ".join(text.split())
    for char, safe in (("&", "&amp;"), ("<", "&lt;"), (">", "&gt;"), ("@", "@​"),
                       ("[", "\\["), ("`", "'"), ("://", ":\u200b//"),
                       ("www.", "www\u200b.")):  # no clickable links from untrusted text
        clean = clean.replace(char, safe)
    return clean


def permalink(full_name: str, sha: str, path: str, line: int) -> str:
    return f"https://github.com/{full_name}/blob/{sha}/{quote(path, safe='/')}#L{line}"


def sort_findings(findings):
    return sorted(findings, key=lambda f: (ORDER.get(f.severity, 3), f.file_path, f.line, f.rule_id))


def review_marker(run_id: int) -> str:
    return f"<!-- pr-sentinel:run={run_id} -->"


def comment_marker(rule_id: str) -> str:
    return f"<!-- pr-sentinel:rule={rule_id} -->"


def origin(finding) -> str:
    if finding.source == "ai":
        return f"AI suspicion, {finding.confidence} confidence, not confirmed"
    return f"{finding.source} scanner"


def inline_comment(finding) -> str:
    head = f"**{finding.severity.upper()}** {code(finding.rule_id)} ({origin(finding)})"
    if finding.source == "ai":
        body = (f"**{plain(finding.message)}**\n\nEvidence: {code(finding.evidence)}\n\n"
                f"Impact: {plain(finding.impact)}\n\nSuggestion: {plain(finding.suggestion)}")
    else:
        advice = ("Remove it, rotate the credential, and load it from the environment."
                  if finding.source == "gitleaks" else "Check whether untrusted input can reach this line.")
        body = f"{plain(finding.message)}\n\n{advice}"
    return f"{head}\n\n{body}\n\n{comment_marker(finding.rule_id)}"


def ai_note(run) -> str:
    record = (run.summary or {}).get("ai", {})
    status = record.get("status", "disabled")
    if status == "ok":
        return f"Scanners and AI review ({code(record['model'])}). AI items are unconfirmed."
    if status == "disabled":
        return "Scanner results only, AI review is off."
    return f"Scanner results only, AI review {status}."


def summary(run, full_name: str, findings, scanners) -> str:
    counted = sort_findings(relevant(findings))
    older = len(findings) - len(counted)
    lines = [f"### PR Sentinel: {run.risk_level} risk", "",
             f"Commit {code(run.head_sha[:10])}. {ai_note(run)}", ""]
    if not counted:
        lines.append("No findings on the changed lines." if run.risk_level == "none"
                     else "No findings, but parts of this PR were not checked.")
    for f in counted[:MAX_LISTED]:
        lines.append(f"- **{f.severity}** {code(f.rule_id)} in {code(f.file_path)} "
                     f"([line {f.line}]({permalink(full_name, run.head_sha, f.file_path, f.line)})) "
                     f"{origin(f)}: {plain(f.message)}")
    if len(counted) > MAX_LISTED:
        lines.append(f"- {len(counted) - MAX_LISTED} more not listed.")
    if older:
        lines += ["", f"{older} finding(s) on lines this PR did not write are not counted."]
    broken = [f"{s.scanner} ({s.status})" for s in scanners if s.status != "ok"]
    if broken:
        lines += ["", f"Scanners that did not finish: {', '.join(broken)}."]
    omitted = (run.summary or {}).get("ai", {}).get("omitted_files") or []
    if omitted:
        lines += ["", f"Too large for AI review: {', '.join(code(p) for p in omitted[:MAX_LISTED])}."]
    skipped = (run.summary or {}).get("skipped", [])
    if skipped:
        lines += ["", "<details><summary>Files not scanned</summary>", ""]
        lines += [f"- {code(s['path'])}: {s['reason']}" for s in skipped[:MAX_LISTED]]
        lines += ["", "</details>"]
    return "\n".join(lines)[:60_000]
