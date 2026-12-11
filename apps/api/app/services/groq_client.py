"""Small provider boundary for Groq's OpenAI-compatible chat API."""

from collections.abc import Iterator
from typing import Any

import httpx

from app.core.config import Settings


class LLMProviderError(RuntimeError):
    pass


class GroqClient:
    def __init__(self, settings: Settings):
        self.key = settings.groq_api_key.get_secret_value()
        self.base_url = settings.llm_base_url.rstrip("/")
        self.model = settings.llm_model
        self.timeout = settings.groq_timeout

    def _headers(self) -> dict[str, str]:
        if not self.key:
            raise LLMProviderError("LLM provider is not configured")
        return {"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"}

    def stream(self, messages: list[dict[str, str]]) -> Iterator[str]:
        payload = {"model": self.model, "messages": messages, "temperature": 0, "stream": True}
        try:
            with httpx.stream(
                "POST",
                f"{self.base_url}/chat/completions",
                headers=self._headers(),
                json=payload,
                timeout=self.timeout,
            ) as response:
                if response.status_code == 429:
                    raise LLMProviderError("LLM rate limit reached")
                response.raise_for_status()
                for line in response.iter_lines():
                    if line.startswith("data: ") and line[6:] != "[DONE]":
                        import json

                        data: dict[str, Any] = json.loads(line[6:])
                        content = data.get("choices", [{}])[0].get("delta", {}).get("content")
                        if content:
                            yield content
        except (httpx.HTTPError, ValueError) as exc:
            raise LLMProviderError("LLM provider unavailable") from exc
