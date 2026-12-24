from __future__ import annotations

import pytest

from app.core.llm.llm_base import ModelUnavailableError, build_system_prompt
from app.core.llm.ollama import OllamaAdapter


def test_ollama_rejects_non_local_host() -> None:
    with pytest.raises(ModelUnavailableError):
        OllamaAdapter("https://api.example.com")


def test_ollama_accepts_loopback_host() -> None:
    adapter = OllamaAdapter("http://127.0.0.1:11434/")
    assert adapter.base_url == "http://127.0.0.1:11434"


def test_build_system_prompt_includes_language_and_clarification() -> None:
    prompt = build_system_prompt("hi-IN", "auto_preserve")
    assert "hi-IN" in prompt
    assert "clarification" in prompt.lower()
