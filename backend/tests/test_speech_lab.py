from __future__ import annotations

import io
import json
import wave
from collections.abc import AsyncIterator
from pathlib import Path

from fastapi.testclient import TestClient

from app.core.audio.asr_base import ASRAdapter, TranscriptSegment, TranscriptionResult
from app.core.eval.metrics import compute_wer_cer
from app.core.llm.llm_base import ChatMessage, LLMAdapter
from app.core.rag.embeddings import HashingEmbedder
from app.main import create_app


def _make_wav_bytes(samples: int = 1600) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(16000)
        wf.writeframes(b"\x00\x00" * samples)
    return buf.getvalue()


class DummyLLMAdapter(LLMAdapter):
    async def health_check(self) -> dict[str, object]:
        return {"available": True, "runtime": "fake", "models": []}

    async def stream_chat(self, messages: list[ChatMessage], model: str) -> AsyncIterator[str]:
        yield "ok"


class StubASR(ASRAdapter):
    def __init__(self, text: str, confidence: float) -> None:
        self.text = text
        self.confidence = confidence

    async def health_check(self) -> dict[str, object]:
        return {"available": True, "runtime": "stub"}

    async def transcribe_pcm16(
        self, pcm16_bytes: bytes, sample_rate: int = 16000, language: str | None = None
    ) -> TranscriptionResult:
        return TranscriptionResult(
            text=self.text,
            language="hi",
            confidence=self.confidence,
            uncertain=self.confidence < 0.6,
            segments=[
                TranscriptSegment(
                    text=self.text,
                    start=0.0,
                    end=1.0,
                    confidence=self.confidence,
                    uncertain=self.confidence < 0.6,
                )
            ],
        )


def test_compute_wer_cer_exact_and_errors() -> None:
    exact = compute_wer_cer("Kal subah meeting hai!", "kal subah meeting hai")
    assert exact.wer == 0.0
    assert exact.cer == 0.0

    err = compute_wer_cer("one two three four", "one two five")
    # 1 substitution (three->five) + 1 deletion (four) = 2 / 4 = 0.5
    assert err.wer == 0.5
    assert err.substitutions == 1
    assert err.deletions == 1


def test_lab_compare_two_models_and_export(tmp_path: Path) -> None:
    app = create_app(
        db_path=tmp_path / "lab.db",
        llm_adapter=DummyLLMAdapter(),
        embedder=HashingEmbedder(dim=64),
        asr_registry={
            "model-a": StubASR("Kal subah 9 baje meeting hai", 0.91),
            "model-b": StubASR("Kal subah nau baje miting hai", 0.62),
        },
    )
    wav_bytes = _make_wav_bytes()

    with TestClient(app) as client:
        models = client.get("/api/lab/models").json()
        assert len(models) == 2

        res = client.post(
            "/api/lab/evaluate",
            files={"file": ("hinglish.wav", wav_bytes, "audio/wav")},
            data={
                "models": "model-a,model-b",
                "reference_transcript": "Kal subah 9 baje meeting hai",
                "language": "hi-IN",
                "error_tags": json.dumps(["code_switching", "named_entities"]),
            },
        )
        assert res.status_code == 200
        body = res.json()
        assert len(body["results"]) == 2
        assert body["results"][0]["metrics"]["wer"] == 0.0
        assert body["results"][1]["metrics"]["wer"] > 0.0
        assert "latency_ms" in body["results"][0]

        runs = client.get("/api/lab/runs").json()
        assert len(runs) == 1

        csv_res = client.get("/api/lab/runs/export", params={"format": "csv"})
        assert csv_res.status_code == 200
        assert "model-a" in csv_res.text and "model-b" in csv_res.text

        json_res = client.get("/api/lab/runs/export", params={"format": "json"})
        assert json_res.status_code == 200
        assert len(json_res.json()) == 1

        assert client.delete(f"/api/lab/runs/{body['id']}").status_code == 200
        assert client.get("/api/lab/runs").json() == []
