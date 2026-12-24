from __future__ import annotations

import asyncio
import io
from pathlib import Path
from typing import Any

from app.core.tts.tts_base import TTSAdapter, TTSUnavailableError


class KokoroTTSAdapter(TTSAdapter):
    """Local Kokoro ONNX TTS adapter (CPU-friendly)."""

    def __init__(
        self,
        model_path: Path | None = None,
        voices_path: Path | None = None,
        default_voice: str = "af_heart",
    ) -> None:
        base_dir = Path(__file__).resolve().parents[4] / "models" / "kokoro"
        self.model_path = model_path or (base_dir / "kokoro-v1.0.onnx")
        self.voices_path = voices_path or (base_dir / "voices-v1.0.bin")
        self.default_voice = default_voice
        self._kokoro: Any = None

    def _load(self) -> Any:
        if self._kokoro is not None:
            return self._kokoro
        try:
            from kokoro_onnx import Kokoro
        except ImportError as exc:
            raise TTSUnavailableError(
                "kokoro-onnx is not installed. Install voice extras: pip install -e 'backend[voice]'"
            ) from exc

        if not self.model_path.exists() or not self.voices_path.exists():
            raise TTSUnavailableError(
                f"Kokoro model files not found at {self.model_path.parent}. "
                "Download kokoro-v1.0.onnx and voices-v1.0.bin locally to enable spoken replies."
            )

        self._kokoro = Kokoro(str(self.model_path), str(self.voices_path))
        return self._kokoro

    async def health_check(self) -> dict[str, object]:
        try:
            import kokoro_onnx  # noqa: F401
        except ImportError:
            return {
                "available": False,
                "runtime": "kokoro-onnx",
                "error": "kokoro-onnx package not installed",
            }
        has_files = self.model_path.exists() and self.voices_path.exists()
        return {
            "available": has_files,
            "runtime": "kokoro-onnx",
            "model_dir": str(self.model_path.parent),
            **({} if has_files else {"error": "Kokoro model/voice files not downloaded"}),
        }

    def _synthesize_sync(self, text: str, language: str, voice: str | None, speed: float) -> bytes:
        import soundfile as sf

        kokoro = self._load()
        lang_code = "hi" if language.lower().startswith("hi") else "en-us"
        samples, sample_rate = kokoro.create(
            text,
            voice=voice or self.default_voice,
            speed=speed,
            lang=lang_code,
        )
        buf = io.BytesIO()
        sf.write(buf, samples, sample_rate, format="WAV", subtype="PCM_16")
        return buf.getvalue()

    async def synthesize_wav(
        self,
        text: str,
        language: str = "en-IN",
        voice: str | None = None,
        speed: float = 1.0,
    ) -> bytes:
        clean = text.strip()
        if not clean:
            return b""
        return await asyncio.to_thread(self._synthesize_sync, clean, language, voice, speed)
