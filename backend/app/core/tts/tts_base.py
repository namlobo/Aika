from __future__ import annotations

from abc import ABC, abstractmethod


class TTSUnavailableError(RuntimeError):
    """Raised when the local TTS runtime or voice model is unavailable."""


class TTSAdapter(ABC):
    """Abstract interface for local Text-to-Speech synthesis."""

    @abstractmethod
    async def health_check(self) -> dict[str, object]:
        """Return TTS availability and voice metadata."""

    @abstractmethod
    async def synthesize_wav(
        self,
        text: str,
        language: str = "en-IN",
        voice: str | None = None,
        speed: float = 1.0,
    ) -> bytes:
        """Synthesize text into WAV-formatted audio bytes."""
