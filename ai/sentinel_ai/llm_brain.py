"""Minimal client for any server that speaks the OpenAI chat completions format."""
import time
from dataclasses import dataclass

import httpx

RETRYABLE = {408, 429, 500, 502, 503, 504}

class LLMError(Exception):
    pass

@dataclass
class Completion:
    text: str
    tokens_in: int
    tokens_out: int

class LLMClient:
    def __init__(self, base_url: str, model: str, api_key: str | None = None, *,
                 max_output_tokens: int = 4000, timeout: float = 60, attempts: int = 3,
                 transport: httpx.BaseTransport | None = None, sleep=time.sleep):
        headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        self._http = httpx.Client(base_url=base_url.rstrip("/") + "/", headers=headers,
                                  timeout=timeout, transport=transport)
        self.model, self.attempts, self._sleep = model, attempts, sleep
        # OpenAI's own API uses the newer field name; compatible servers expect the older one.
        key = "max_completion_tokens" if "api.openai.com" in base_url else "max_tokens"
        self._limit = {key: max_output_tokens}

    def _post(self, body: dict) -> httpx.Response:
        for attempt in range(1, self.attempts + 1):
            try:
                response = self._http.post("chat/completions", json=body)
                if response.status_code not in RETRYABLE:
                    return response
                problem = f"HTTP {response.status_code}"
            except httpx.TransportError as exc:
                problem = type(exc).__name__
            if attempt < self.attempts:
                self._sleep(2 ** attempt)
        raise LLMError(f"model unavailable after {self.attempts} attempts: {problem}")

    def complete(self, messages: list[dict], schema: dict) -> Completion:
        body = {"model": self.model, "messages": messages, **self._limit,
                "response_format": {"type": "json_schema",
                                    "json_schema": {"name": "review", "schema": schema}}}
        response = self._post(body)
        if response.status_code == 400:  # not every server accepts a schema; plain JSON mode
            response = self._post({**body, "response_format": {"type": "json_object"}})
        if response.status_code >= 400:
            # The body is not included: providers may echo the prompt, which holds private code.
            raise LLMError(f"model request failed: HTTP {response.status_code}")
        try:
            data = response.json()
            choice = data["choices"][0]
            text = choice["message"]["content"]
            usage = data.get("usage") or {}
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise LLMError("unreadable model response") from exc
        if choice.get("finish_reason") == "length":
            raise LLMError("model response was cut off")
        if not isinstance(text, str):
            raise LLMError("model returned no text")
        return Completion(text, int(usage.get("prompt_tokens") or 0),
                          int(usage.get("completion_tokens") or 0))
