from __future__ import annotations

import json
import struct
from collections.abc import AsyncIterator
from pathlib import Path

from fastapi.testclient import TestClient

from app.core.audio.asr_base import ASRAdapter, TranscriptSegment, TranscriptionResult
from app.core.language import build_uncertainty_note, detect_scripts, get_language_capabilities
from app.core.llm.llm_base import ChatMessage, LLMAdapter, build_system_prompt
from app.core.tts.tts_base import TTSAdapter, TTSUnavailableError
from app.main import create_app


class CapturePromptLLMAdapter(LLMAdapter):
    def __init__(self) -> None:
        self.last_system_prompt = ""

    async def health_check(self) -> dict[str, object]:
        return {"available": True, "runtime": "fake", "models": ["qwen2.5:3b"]}

    async def stream_chat(self, messages: list[ChatMessage], model: str) -> AsyncIterator[str]:
        self.last_system_prompt = messages[0].content
        yield "Could you clarify what you meant by 'koso asa'?"


class UncertainASRAdapter(ASRAdapter):
    async def health_check(self) -> dict[str, object]:
        return {"available": True, "runtime": "fake-asr"}

    async def transcribe_pcm16(
        self, pcm16_bytes: bytes, sample_rate: int = 16000, language: str | None = None
    ) -> TranscriptionResult:
        return TranscriptionResult(
            text="Aaj weather koso asa?",
            language="kok",
            confidence=0.48,
            uncertain=True,
            segments=[
                TranscriptSegment(text="Aaj weather", start=0.0, end=0.6, confidence=0.88, uncertain=False),
                TranscriptSegment(text="koso asa?", start=0.6, end=1.2, confidence=0.35, uncertain=True),
            ],
        )


class DummyTTSAdapter(TTSAdapter):
    async def health_check(self) -> dict[str, object]:
        return {"available": False, "runtime": "dummy"}

    async def synthesize_wav(
        self, text: str, language: str = "en-IN", voice: str | None = None, speed: float = 1.0
    ) -> bytes:
        raise TTSUnavailableError("disabled in test")


def test_detect_scripts_identifies_code_switching() -> None:
    scripts = detect_scripts("ನನ್ನ lecture notes ಇಂದ explain ಮಾಡು")
    assert "Kannada" in scripts
    assert "Latin" in scripts


def test_language_capabilities_exposes_honest_support_levels(tmp_path: Path) -> None:
    app = create_app(db_path=tmp_path / "lang.db", llm_adapter=CapturePromptLLMAdapter())
    with TestClient(app) as client:
        res = client.get("/api/languages")
        assert res.status_code == 200
        langs = {item["code"]: item for item in res.json()}
        assert langs["en-IN"]["support_level"] == "supported"
        assert langs["kn-IN"]["support_level"] == "partial"
        assert langs["kok-IN"]["support_level"] == "experimental"


def test_uncertainty_note_passed_to_llm_in_voice_turn(tmp_path: Path) -> None:
    llm = CapturePromptLLMAdapter()
    app = create_app(
        db_path=tmp_path / "uncertain.db",
        llm_adapter=llm,
        asr_adapter=UncertainASRAdapter(),
        tts_adapter=DummyTTSAdapter(),
    )
    tone = struct.pack("<480h", *([2500] * 480))
    with TestClient(app) as client:
        with client.websocket_connect("/ws/voice") as ws:
            ws.send_text(json.dumps({"type": "start", "language": "kok-IN", "code_switch_mode": "auto_preserve"}))
            assert ws.receive_json()["state"] == "listening"
            for _ in range(4):
                ws.send_bytes(tone)
            ws.send_text(json.dumps({"type": "end_utterance"}))

            transcript_ev = None
            while True:
                msg = ws.receive_json()
                if msg["type"] == "transcript":
                    transcript_ev = msg
                if msg.get("type") == "state" and msg.get("state") == "idle":
                    break

            assert transcript_ev is not None
            assert transcript_ev["uncertain"] is True
            assert len(transcript_ev["segments"]) == 2
            assert transcript_ev["segments"][1]["uncertain"] is True
            assert "koso asa?" in llm.last_system_prompt


def test_eval_samples_file_is_valid() -> None:
    samples_path = Path(__file__).resolve().parents[2] / "evals" / "indian_codeswitch_samples" / "samples.json"
    data = json.loads(samples_path.read_text(encoding="utf-8"))
    assert len(data) >= 5
    assert all("input_text" in item and "language_pair" in item for item in data)


def test_build_uncertainty_note_and_system_prompt() -> None:
    note = build_uncertainty_note(["koso asa"])
    prompt = build_system_prompt("kn-IN", "prefer_regional", uncertainty_note=note, detected_scripts=["Kannada", "Latin"])
    assert "koso asa" in prompt
    assert "Kannada, Latin" in prompt
    assert get_language_capabilities()
