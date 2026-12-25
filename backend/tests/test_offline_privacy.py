from __future__ import annotations

import os
import socket
from collections.abc import AsyncIterator
from pathlib import Path

from fastapi.testclient import TestClient

from app.core.hardware import detect_hardware
from app.core.llm.llm_base import ChatMessage, LLMAdapter
from app.core.rag.embeddings import HashingEmbedder
from app.main import create_app


class OfflineFakeLLM(LLMAdapter):
    async def health_check(self) -> dict[str, object]:
        return {"available": True, "runtime": "offline-fake", "models": ["qwen2.5:3b"]}

    async def stream_chat(self, messages: list[ChatMessage], model: str) -> AsyncIterator[str]:
        yield "Offline local response."


def test_hardware_detection_returns_valid_profile() -> None:
    hw = detect_hardware()
    assert hw.device in {"cpu", "cuda"}
    assert hw.asr_compute_type in {"int8", "float16"}
    assert hw.cpu_count >= 1


def test_strict_offline_mode_zero_outbound_network_and_full_wipe(
    tmp_path: Path, monkeypatch
) -> None:
    """Block all non-loopback socket connections and verify end-to-end local workflows."""
    real_connect = socket.socket.connect

    def guarded_connect(self: socket.socket, address) -> None:
        host = address[0] if isinstance(address, tuple) else str(address)
        if host not in {"127.0.0.1", "::1", "localhost"}:
            raise AssertionError(f"Blocked outbound network connection to {host} in offline mode!")
        return real_connect(self, address)

    monkeypatch.setattr(socket.socket, "connect", guarded_connect)

    app = create_app(
        db_path=tmp_path / "offline.db",
        llm_adapter=OfflineFakeLLM(),
        embedder=HashingEmbedder(dim=64),
        allowed_root=tmp_path,
    )
    with TestClient(app) as client:
        # Enable strict offline mode
        res = client.put("/api/settings", json={"offline_mode": True})
        assert res.status_code == 200
        assert os.environ.get("HF_HUB_OFFLINE") == "1"
        assert os.environ.get("TRANSFORMERS_OFFLINE") == "1"

        # Health includes hardware profile
        health = client.get("/api/health").json()
        assert "hardware" in health

        # RAG upload + chat + memory + tools all work with outbound sockets blocked
        up = client.post(
            "/api/knowledge/upload",
            files={"file": ("offline_note.txt", b"Local offline knowledge.", "text/plain")},
        )
        assert up.status_code == 201
        assert client.post("/api/memory", json={"content": "Local memory"}).status_code == 201
        assert client.post("/api/chat/stream", json={"message": "Hello offline"}).status_code == 200

        # Full data wipe clears all tables
        wipe = client.delete("/api/data").json()
        assert wipe["deleted_conversations"] >= 1
        assert wipe["deleted_documents"] >= 1
        assert wipe["deleted_memories"] >= 1
        assert client.get("/api/conversations").json() == []
        assert client.get("/api/knowledge").json() == []
        assert client.get("/api/memory").json() == []

        # Restore offline_mode flag
        client.put("/api/settings", json={"offline_mode": False})
