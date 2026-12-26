# ai

A Python package the backend worker imports. It has no database or GitHub access.

| Module | Job |
|---|---|
| `llm_brain.py` | OpenAI-compatible chat completions, bounded retries |
| `prompt.py` | Bounded prompt, secret redaction, untrusted-data boundary |
| `schemas.py` | Pydantic shapes for input and output |
| `review.py` | Call, validate, repair once, check evidence, deduplicate |

```bash
pip install -e . pytest && pytest
```
