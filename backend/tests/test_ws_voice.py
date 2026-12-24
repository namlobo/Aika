from __future__ import annotations

import asyncio
import json
import struct
from collections.abc import AsyncIterator
from pathlib import Path

from fastapi.testclient import TestClient

from app.core.audio.asr_base import ASRAdapter, TranscriptSegment, TranscriptionResult
from app.core.audio.vad import EnergyVAD
from app.core.llm.llm_base import ChatMessage, LLMAdapter
from app.core.tts.tts_base import TTSAdapter, TTSUnavailableError
from app.main import create_app


def _make_tone_pcm16(amplitude: int = 3000, samples: int = 480) -> bytes:
    return struct.pack(f"<{samples}h", *([amplitude] * samples))


class FakeASRAdapter(ASRAdapter):
    async def health_check(self) -> dict[str, object]:
        return {"available": True, "runtime": "fake-asr"}

    async def transcribe_pcm16(
        self, pcm16_bytes: bytes, sample_rate: int = 16000, language: str | None = None
    ) -> TranscriptionResult:
        return TranscriptionResult(
            text="Namskara Aika, how are you?",
            language="kn",
            confidence=0.82,
            uncertain=False,
            segments=[
                TranscriptSegment(
                    text="Namskara Aika, how are you?",
                    start=0.0,
                    end=1.2,
                    confidence=0.82,
                    uncertain=False,
                )
            ],
        )


class FakeSlowLLMAdapter(LLMAdapter):
    async def health_check(self) -> dict[str, object]:
        return {"available": True, "runtime": "fake-llm", "models": ["qwen2.5:3b"]}

    async def stream_chat(self, messages: list[ChatMessage], model: str) -> AsyncIterator[str]:
        yield "Hello! "
        await asyncio.sleep(0.02)
        yield "I am doing great."


class FakeTTSAdapter(TTSAdapter):
    def __init__(self, unavailable: bool = False) -> None:
        self.unavailable = unavailable

    async def health_check(self) -> dict[str, object]:
        return {"available": not self.unavailable, "runtime": "fake-tts"}

    async def synthesize_wav(
        self, text: str, language: str = "en-IN", voice: str | None = None, speed: float = 1.0
    ) -> bytes:
        if self.unavailable:
            raise TTSUnavailableError("TTS model not downloaded")
        return b"RIFFfakewavbytes"


def test_energy_vad_detects_speech_and_silence() -> None:
    vad = EnergyVAD(energy_threshold=500.0, min_speech_frames=2, silence_hangover_frames=2)
    silence = _make_tone_pcm16(amplitude=10)
    speech = _make_tone_pcm16(amplitude=2500)

    assert vad.process_frame(silence).state == "silence"
    assert vad.process_frame(speech).state == "silence"
    assert vad.process_frame(speech).state == "speech_start"
    assert vad.process_frame(silence).state == "speech_continue"
    end_ev = vad.process_frame(silence)
    assert end_ev.state == "speech_end"
    assert len(end_ev.speech_audio) > 0


def test_ws_voice_end_to_end_and_tts_audio(tmp_path: Path) -> None:
    app = create_app(
        db_path=tmp_path / "voice.db",
        llm_adapter=FakeSlowLLMAdapter(),
        asr_adapter=FakeASRAdapter(),
        tts_adapter=FakeTTSAdapter(),
    )
    with TestClient(app) as client:
        with client.websocket_connect("/ws/voice") as ws:
            ws.send_text(json.dumps({"type": "start", "language": "kn-IN"}))
            assert ws.receive_json() == {"type": "state", "state": "listening"}

            speech = _make_tone_pcm16(amplitude=3000)
            for _ in range(4):
                ws.send_bytes(speech)
            ws.send_text(json.dumps({"type": "end_utterance"}))

            events = []
            audio_chunks = []
            while True:
                msg = ws.receive()
                if msg.get("text"):
                    payload = json.loads(msg["text"])
                    events.append(payload)
                    if payload.get("type") == "state" and payload.get("state") == "idle":
                        break
                elif msg.get("bytes"):
                    audio_chunks.append(msg["bytes"])

            types = [e["type"] for e in events]
            assert "transcript" in types
            assert "llm_delta" in types
            assert "done" in types
            assert len(audio_chunks) >= 1
            assert audio_chunks[0] == b"RIFFfakewavbytes"


def test_ws_voice_interrupt_cancels_cleanly(tmp_path: Path) -> None:
    app = create_app(
        db_path=tmp_path / "interrupt.db",
        llm_adapter=FakeSlowLLMAdapter(),
        asr_adapter=FakeASRAdapter(),
        tts_adapter=FakeTTSAdapter(unavailable=True),
    )
    with TestClient(app) as client:
        with client.websocket_connect("/ws/voice") as ws:
            ws.send_text(json.dumps({"type": "start", "language": "en-IN"}))
            assert ws.receive_json() == {"type": "state", "state": "listening"}

            ws.send_text(json.dumps({"type": "interrupt"}))
            assert ws.receive_json() == {"type": "interrupted"}
            assert ws.receive_json() == {"type": "state", "state": "idle"}
