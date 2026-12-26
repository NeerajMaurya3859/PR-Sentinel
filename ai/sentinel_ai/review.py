"""Ask the model, validate the shape, then check each claim against the code we sent."""
import time

from pydantic import ValidationError

from sentinel_ai import prompt
from sentinel_ai.llm_brain import LLMClient, LLMError
from sentinel_ai.schemas import AIFinding, ReviewOutput, ReviewRequest, ReviewResult

MAX_FINDINGS = 10
RANK = {"high": 0, "medium": 1, "low": 2}

def parse(text: str) -> ReviewOutput:
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[-1].rsplit("```", 1)[0]
    return ReviewOutput.model_validate_json(text)

def grounded(finding: AIFinding, shown: dict[str, dict[int, str]]) -> bool:
    """The file and line must be ones we sent, and the quoted code must really be on that line."""
    line = shown.get(finding.file_path, {}).get(finding.line)
    if line is None or line == prompt.REDACTED:
        return False
    quoted, actual = " ".join(finding.evidence.split()), " ".join(line.split())
    return len(quoted) >= min(6, len(actual)) and quoted in actual

def review(client: LLMClient, request: ReviewRequest) -> ReviewResult:
    messages, shown, omitted = prompt.build(request)
    if not shown:
        return ReviewResult([], 0, 0, 0, 0, omitted)
    schema = ReviewOutput.model_json_schema()
    tokens_in = tokens_out = 0
    started = time.monotonic()
    for attempt in (1, 2):  # one chance to repair malformed output
        completion = client.complete(messages, schema)
        tokens_in += completion.tokens_in
        tokens_out += completion.tokens_out
        try:
            output = parse(completion.text)
            break
        except ValidationError as exc:
            if attempt == 2:
                raise LLMError("model output did not match the schema") from exc
            messages = messages + [
                {"role": "assistant", "content": completion.text[:4000]},
                {"role": "user", "content": "That did not match the schema. Reply with JSON only."}]

    scanned = {(n.file_path, n.line) for n in request.scanner_notes}
    kept: dict[tuple[str, int], AIFinding] = {}
    rejected = 0
    for finding in sorted(output.findings, key=lambda f: (RANK[f.severity], RANK[f.confidence])):
        key = (finding.file_path, finding.line)
        if not grounded(finding, shown):
            rejected += 1
        elif key not in scanned and key not in kept and len(kept) < MAX_FINDINGS:
            kept[key] = finding
    latency = int((time.monotonic() - started) * 1000)
    return ReviewResult(list(kept.values()), tokens_in, tokens_out, latency, rejected, omitted)
