from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from dataclasses import dataclass


class ModelUnavailableError(RuntimeError):
    """Raised when the configured local LLM runtime or model is not available."""


@dataclass(frozen=True)
class ChatMessage:
    role: str
    content: str


def build_system_prompt(
    language: str,
    code_switch_mode: str,
    uncertainty_note: str = "",
    detected_scripts: list[str] | None = None,
) -> str:
    """Build a language-aware system prompt for Indian multilingual & code-switched speech."""
    mode_instruction = {
        "auto_preserve": "Match the user's natural language mix (code-switching) and preserve regional expressions where translation is unnecessary.",
        "prefer_regional": f"Respond primarily in the user's selected language ({language}), keeping technical terms natural.",
        "prefer_english": "Respond primarily in clear English while respecting and understanding regional terms.",
    }.get(code_switch_mode, "Match the user's natural language mix.")

    script_hint = ""
    if detected_scripts and len(detected_scripts) > 1:
        script_hint = f" The user's input mixes scripts ({', '.join(detected_scripts)}); preserve that natural mix."

    parts = [
        "You are Aika, a voice-first AI assistant designed for Indian languages, regional dialects, "
        "and naturally mixed-language conversations. Keep responses concise, conversational, and easy to read or hear aloud. "
        f"Preferred language context: {language}. {mode_instruction}{script_hint} "
        "If the user's input appears ambiguous or uncertain, politely ask for clarification rather than guessing."
    ]
    if uncertainty_note:
        parts.append(uncertainty_note)
    return " ".join(parts)


class LLMAdapter(ABC):
    """Abstract interface for local LLM inference backends."""

    @abstractmethod
    async def health_check(self) -> dict[str, object]:
        """Return runtime status and available local models."""

    @abstractmethod
    async def stream_chat(
        self,
        messages: list[ChatMessage],
        model: str,
    ) -> AsyncIterator[str]:
        """Yield response text deltas from the local model."""
