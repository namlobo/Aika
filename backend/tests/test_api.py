from __future__ import annotations

from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.llm.llm_base import ChatMessage, LLMAdapter, ModelUnavailableError
from app.main import create_app


class FakeLLMAdapter(LLMAdapter):
    def __init__(self, fail: bool = False) -> None:
        self.fail = fail

    async def health_check(self) -> dict[str, object]:
        return {"available": not self.fail, "runtime": "fake", "models": ["qwen2.5:3b"]}

    async def stream_chat(self, messages: list[ChatMessage], model: str) -> AsyncIterator[str]:
        if self.fail:
            raise ModelUnavailableError("Local runtime unavailable")
        yield "Namaskara! "
        yield "How can I help you today?"


def test_health_and_models(tmp_path: Path) -> None:
    app = create_app(db_path=tmp_path / "test.db", llm_adapter=FakeLLMAdapter())
    with TestClient(app) as client:
        res = client.get("/api/health")
        assert res.status_code == 200
        body = res.json()
        assert body["status"] == "ok"
        assert body["llm"]["available"] is True

        models_res = client.get("/api/models")
        assert models_res.status_code == 200
        models = models_res.json()
        assert any(m["id"] == "qwen2.5:3b" for m in models)


def test_settings_update_and_offline_mode(tmp_path: Path) -> None:
    app = create_app(db_path=tmp_path / "test.db", llm_adapter=FakeLLMAdapter())
    with TestClient(app) as client:
        res = client.put(
            "/api/settings",
            json={"default_language": "kn-IN", "offline_mode": True, "code_switch_mode": "auto_preserve"},
        )
        assert res.status_code == 200
        data = res.json()
        assert data["default_language"] == "kn-IN"
        assert data["offline_mode"] is True

        # Reset offline_mode so it doesn't leak into process env
        client.put("/api/settings", json={"offline_mode": False})


def test_conversation_crud_and_chat_stream(tmp_path: Path) -> None:
    app = create_app(db_path=tmp_path / "test.db", llm_adapter=FakeLLMAdapter())
    with TestClient(app) as client:
        res = client.post("/api/chat/stream", json={"message": "Hey Aika, Kannada + English mix ok na?"})
        assert res.status_code == 200
        assert "Namaskara!" in res.text
        assert '"type": "done"' in res.text

        convs = client.get("/api/conversations").json()
        assert len(convs) == 1
        conv_id = convs[0]["id"]

        detail = client.get(f"/api/conversations/{conv_id}").json()
        assert len(detail["messages"]) == 2
        assert detail["messages"][0]["role"] == "user"
        assert detail["messages"][1]["role"] == "assistant"

        # Search works
        search = client.get("/api/conversations", params={"q": "Kannada"}).json()
        assert len(search) == 1

        # Delete works
        del_res = client.delete(f"/api/conversations/{conv_id}")
        assert del_res.status_code == 200
        assert client.get("/api/conversations").json() == []


def test_chat_stream_reports_model_unavailable_without_cloud_fallback(tmp_path: Path) -> None:
    app = create_app(db_path=tmp_path / "test.db", llm_adapter=FakeLLMAdapter(fail=True))
    with TestClient(app) as client:
        res = client.post("/api/chat/stream", json={"message": "Hello"})
        assert res.status_code == 200
        assert '"code": "MODEL_UNAVAILABLE"' in res.text
