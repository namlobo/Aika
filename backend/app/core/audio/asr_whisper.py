from __future__ import annotations

import asyncio
import math
from typing import Any

from app.core.audio.asr_base import (
    ASRAdapter,
    ASRUnavailableError,
    TranscriptSegment,
    TranscriptionResult,
)


def _pcm16_bytes_to_float32(pcm16_bytes: bytes) -> Any:
    import numpy as np

    audio_i16 = np.frombuffer(pcm16_bytes, dtype=np.int16)
    return audio_i16.astype(np.float32) / 32768.0


def _map_language_hint(language: str | None) -> str | None:
    if not language:
        return None
    # Convert BCP-47 like "hi-IN" or "en-IN" to Whisper ISO-639-1 code
    base = language.split("-")[0].lower()
    if base == "kok":
        # Whisper does not have a dedicated Konkani code; auto-detect handles mixed speech better
        return None
    return base


class FasterWhisperAdapter(ASRAdapter):
    """Local faster-whisper ASR adapter (CPU int8 by default)."""

    def __init__(
        self,
        model_size: str = "small",
        device: str = "cpu",
        compute_type: str = "int8",
        uncertainty_threshold: float = 0.55,
    ) -> None:
        self.model_size = model_size
        self.device = device
        self.compute_type = compute_type
        self.uncertainty_threshold = uncertainty_threshold
        self._model: Any = None

    def _load_model(self) -> Any:
        if self._model is not None:
            return self._model
        try:
            from faster_whisper import WhisperModel
        except ImportError as exc:
            raise ASRUnavailableError(
                "faster-whisper is not installed. Install voice extras: pip install -e 'backend[voice]'"
            ) from exc

        try:
            self._model = WhisperModel(
                self.model_size,
                device=self.device,
                compute_type=self.compute_type,
            )
            return self._model
        except Exception as exc:
            raise ASRUnavailableError(
                f"Failed to load faster-whisper model '{self.model_size}': {exc}"
            ) from exc

    async def health_check(self) -> dict[str, object]:
        try:
            import faster_whisper  # noqa: F401

            return {
                "available": True,
                "runtime": "faster-whisper",
                "model": self.model_size,
                "device": self.device,
                "compute_type": self.compute_type,
            }
        except ImportError:
            return {
                "available": False,
                "runtime": "faster-whisper",
                "model": self.model_size,
                "error": "faster-whisper package not installed",
            }

    def _transcribe_sync(self, pcm16_bytes: bytes, language: str | None) -> TranscriptionResult:
        if not pcm16_bytes:
            return TranscriptionResult(
                text="",
                language=language or "en",
                confidence=0.0,
                uncertain=True,
                segments=[],
            )
        model = self._load_model()
        audio = _pcm16_bytes_to_float32(pcm16_bytes)
        lang_hint = _map_language_hint(language)

        segments_iter, info = model.transcribe(
            audio,
            language=lang_hint,
            beam_size=5,
            vad_filter=False,
        )
        segments: list[TranscriptSegment] = []
        texts: list[str] = []
        confidences: list[float] = []

        for seg in segments_iter:
            # avg_logprob is <= 0; exp(avg_logprob) maps roughly to [0, 1]
            conf = max(0.0, min(1.0, math.exp(getattr(seg, "avg_logprob", -1.0))))
            uncertain = conf < self.uncertainty_threshold
            seg_text = seg.text.strip()
            if seg_text:
                texts.append(seg_text)
                confidences.append(conf)
                segments.append(
                    TranscriptSegment(
                        text=seg_text,
                        start=float(seg.start),
                        end=float(seg.end),
                        confidence=round(conf, 3),
                        uncertain=uncertain,
                    )
                )

        avg_conf = round(sum(confidences) / len(confidences), 3) if confidences else 0.0
        detected_lang = getattr(info, "language", None) or (lang_hint or "en")
        full_text = " ".join(texts).strip()
        return TranscriptionResult(
            text=full_text,
            language=detected_lang,
            confidence=avg_conf,
            uncertain=(avg_conf < self.uncertainty_threshold) or not full_text,
            segments=segments,
        )

    async def transcribe_pcm16(
        self,
        pcm16_bytes: bytes,
        sample_rate: int = 16000,
        language: str | None = None,
    ) -> TranscriptionResult:
        if sample_rate != 16000:
            raise ValueError("FasterWhisperAdapter expects 16000 Hz PCM16 audio")
        return await asyncio.to_thread(self._transcribe_sync, pcm16_bytes, language)
