from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class TranscriptSegment:
    text: str
    start: float
    end: float
    confidence: float
    uncertain: bool


@dataclass(frozen=True)
class TranscriptionResult:
    text: str
    language: str
    confidence: float
    uncertain: bool
    segments: list[TranscriptSegment]


class ASRUnavailableError(RuntimeError):
    """Raised when the local ASR model or runtime cannot be loaded."""


class ASRAdapter(ABC):
    """Abstract interface for local Speech-to-Text backends."""

    @abstractmethod
    async def health_check(self) -> dict[str, object]:
        """Return ASR runtime availability and model info."""

    @abstractmethod
    async def transcribe_pcm16(
        self,
        pcm16_bytes: bytes,
        sample_rate: int = 16000,
        language: str | None = None,
    ) -> TranscriptionResult:
        """Transcribe raw 16-bit mono PCM audio bytes."""
