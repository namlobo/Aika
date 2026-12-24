from __future__ import annotations

import json
from collections.abc import AsyncIterator
from urllib.parse import urlparse

import httpx

from app.core.llm.llm_base import ChatMessage, LLMAdapter, ModelUnavailableError


def _ensure_loopback_url(base_url: str) -> str:
    """Prevent accidental non-local LLM calls; Aika only allows loopback runtimes."""
    parsed = urlparse(base_url)
    if parsed.hostname not in {"127.0.0.1", "localhost", "::1"}:
        raise ModelUnavailableError(
            f"Refusing non-local LLM host '{parsed.hostname}'. Aika requires local-only inference."
        )
    return base_url.rstrip("/")


class OllamaAdapter(LLMAdapter):
    """Local Ollama HTTP streaming adapter."""

    def __init__(self, base_url: str = "http://127.0.0.1:11434") -> None:
        self.base_url = _ensure_loopback_url(base_url)

    async def health_check(self) -> dict[str, object]:
        try:
            async with httpx.AsyncClient(timeout=2.5) as client:
                resp = await client.get(f"{self.base_url}/api/tags")
                resp.raise_for_status()
                data = resp.json()
                models = [m.get("name", "") for m in data.get("models", [])]
                return {"available": True, "runtime": "ollama", "models": models}
        except Exception as exc:
            return {"available": False, "runtime": "ollama", "models": [], "error": str(exc)}

    async def stream_chat(
        self,
        messages: list[ChatMessage],
        model: str,
    ) -> AsyncIterator[str]:
        payload = {
            "model": model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "stream": True,
        }
        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                async with client.stream("POST", f"{self.base_url}/api/chat", json=payload) as resp:
                    if resp.status_code == 404:
                        raise ModelUnavailableError(
                            f"Local model '{model}' is not installed in Ollama. Run: ollama pull {model}"
                        )
                    resp.raise_for_status()
                    async for line in resp.aiter_lines():
                        if not line:
                            continue
                        chunk = json.loads(line)
                        if "error" in chunk:
                            raise ModelUnavailableError(str(chunk["error"]))
                        content = chunk.get("message", {}).get("content", "")
                        if content:
                            yield content
        except ModelUnavailableError:
            raise
        except httpx.ConnectError as exc:
            raise ModelUnavailableError(
                "Local Ollama runtime is not running on 127.0.0.1:11434. Start Ollama or check Settings."
            ) from exc
        except Exception as exc:
            raise ModelUnavailableError(f"Local LLM inference failed: {exc}") from exc
