"""Structured JSON chat client for local Ollama inference."""

from __future__ import annotations

import json
import re
from typing import Protocol

import httpx


class LLMChatError(RuntimeError):
    """Raised when the chat model times out or returns invalid JSON."""


class ChatProvider(Protocol):
    """Protocol implemented by OllamaChatClient or deterministic test doubles."""

    def chat_json(self, *, system_prompt: str, user_prompt: str) -> dict: ...


_JSON_OBJ_RE = re.compile(r"\{[\s\S]*\}")


class OllamaChatClient:
    """Calls Ollama /api/chat in JSON mode with bounded timeout."""

    def __init__(
        self,
        *,
        base_url: str,
        model: str,
        timeout_seconds: float = 60.0,
        temperature: float = 0.1,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout_seconds = timeout_seconds
        self.temperature = temperature

    def chat_json(self, *, system_prompt: str, user_prompt: str) -> dict:
        try:
            with httpx.Client(timeout=self.timeout_seconds) as client:
                resp = client.post(
                    f"{self.base_url}/api/chat",
                    json={
                        "model": self.model,
                        "stream": False,
                        "format": "json",
                        "options": {"temperature": self.temperature},
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_prompt},
                        ],
                    },
                )
                resp.raise_for_status()
                body = resp.json()
        except httpx.TimeoutException as exc:
            raise LLMChatError(f"Ollama chat timed out after {self.timeout_seconds}s") from exc
        except Exception as exc:
            raise LLMChatError(f"Ollama chat error: {exc}") from exc

        content = (body.get("message") or {}).get("content", "")
        if not content:
            raise LLMChatError("Ollama returned empty message content.")

        try:
            parsed = json.loads(content)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            match = _JSON_OBJ_RE.search(content)
            if match:
                try:
                    parsed = json.loads(match.group(0))
                    if isinstance(parsed, dict):
                        return parsed
                except json.JSONDecodeError:
                    pass
        raise LLMChatError("Ollama response was not a valid JSON object.")
