from __future__ import annotations

import struct
from dataclasses import dataclass
from typing import Literal


@dataclass
class VADEvent:
    state: Literal["silence", "speech_start", "speech_continue", "speech_end"]
    speech_audio: bytes = b""


class EnergyVAD:
    """
    Lightweight streaming Voice Activity Detector on 16kHz PCM16 frames.

    Uses RMS energy with hangover frames so it works out-of-the-box on CPU
    without requiring PyTorch, and can be swapped with SileroVAD seamlessly.
    """

    def __init__(
        self,
        sample_rate: int = 16000,
        energy_threshold: float = 500.0,
        min_speech_frames: int = 3,
        silence_hangover_frames: int = 18,
    ) -> None:
        self.sample_rate = sample_rate
        self.energy_threshold = energy_threshold
        self.min_speech_frames = min_speech_frames
        self.silence_hangover_frames = silence_hangover_frames
        self.reset()

    def reset(self) -> None:
        self._in_speech = False
        self._speech_frames = 0
        self._silence_frames = 0
        self._buffer = bytearray()

    @staticmethod
    def _rms(pcm16_bytes: bytes) -> float:
        count = len(pcm16_bytes) // 2
        if count == 0:
            return 0.0
        samples = struct.unpack(f"<{count}h", pcm16_bytes[: count * 2])
        mean_sq = sum(s * s for s in samples) / count
        return mean_sq**0.5

    def process_frame(self, pcm16_bytes: bytes) -> VADEvent:
        rms = self._rms(pcm16_bytes)
        is_speech = rms >= self.energy_threshold

        if is_speech:
            self._buffer.extend(pcm16_bytes)
            self._silence_frames = 0
            self._speech_frames += 1
            if not self._in_speech and self._speech_frames >= self.min_speech_frames:
                self._in_speech = True
                return VADEvent(state="speech_start")
            if self._in_speech:
                return VADEvent(state="speech_continue")
            return VADEvent(state="silence")

        if self._in_speech:
            self._buffer.extend(pcm16_bytes)
            self._silence_frames += 1
            if self._silence_frames >= self.silence_hangover_frames:
                audio = bytes(self._buffer)
                self.reset()
                return VADEvent(state="speech_end", speech_audio=audio)
            return VADEvent(state="speech_continue")

        # Not in speech and below threshold: discard pre-speech noise
        self._speech_frames = 0
        self._buffer.clear()
        return VADEvent(state="silence")

    def flush(self) -> bytes:
        """Return any buffered speech audio and reset state."""
        audio = bytes(self._buffer) if self._in_speech or self._speech_frames > 0 else b""
        self.reset()
        return audio
