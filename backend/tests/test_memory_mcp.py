from __future__ import annotations

from collections.abc import AsyncIterator
from pathlib import Path

from fastapi.testclient import TestClient

from app.core.llm.llm_base import ChatMessage, LLMAdapter
from app.core.rag.embeddings import HashingEmbedder
from app.main import create_app


class CaptureMemoryLLMAdapter(LLMAdapter):
    def __init__(self) -> None:
        self.last_system_prompt = ""

    async def health_check(self) -> dict[str, object]:
        return {"available": True, "runtime": "fake", "models": ["qwen2.5:3b"]}

    async def stream_chat(self, messages: list[ChatMessage], model: str) -> AsyncIterator[str]:
        self.last_system_prompt = messages[0].content
        yield "Got it!"


def test_user_approved_memory_crud_and_prompt_injection(tmp_path: Path) -> None:
    llm = CaptureMemoryLLMAdapter()
    app = create_app(
        db_path=tmp_path / "mem.db",
        llm_adapter=llm,
        embedder=HashingEmbedder(dim=64),
    )
    with TestClient(app) as client:
        # Unapproved memory should NOT enter system prompt
        unapproved = client.post(
            "/api/memory",
            json={"content": "Secret unapproved fact", "approved": False},
        )
        assert unapproved.status_code == 201

        approved = client.post(
            "/api/memory",
            json={"content": "User prefers Konkani + English explanations", "approved": True},
        )
        assert approved.status_code == 201
        mem_id = approved.json()["id"]

        client.post("/api/chat/stream", json={"message": "Hello"})
        assert "User prefers Konkani + English explanations" in llm.last_system_prompt
        assert "Secret unapproved fact" not in llm.last_system_prompt

        # Edit & delete
        upd = client.patch(f"/api/memory/{mem_id}", json={"content": "User speaks Konkani"})
        assert upd.status_code == 200
        assert upd.json()["content"] == "User speaks Konkani"

        assert client.delete(f"/api/memory/{mem_id}").status_code == 200


def test_mcp_tool_permissions_confirmation_and_path_safety(tmp_path: Path) -> None:
    (tmp_path / "notes.txt").write_text("hello", encoding="utf-8")
    app = create_app(
        db_path=tmp_path / "tools.db",
        llm_adapter=CaptureMemoryLLMAdapter(),
        embedder=HashingEmbedder(dim=64),
        allowed_root=tmp_path,
    )
    with TestClient(app) as client:
        tools = {t["name"]: t for t in client.get("/api/tools").json()}
        assert tools["create_note"]["permission"] == "ask"
        assert tools["list_notes"]["permission"] == "allow"

        # Sensitive 'ask' tool requires confirmation
        unconfirmed = client.post(
            "/api/tools/execute",
            json={"tool_name": "create_note", "arguments": {"title": "Buy milk", "content": "2L"}},
        )
        assert unconfirmed.status_code == 200
        assert unconfirmed.json()["status"] == "confirmation_required"

        # Confirmed execution succeeds and wraps output in untrusted delimiters
        confirmed = client.post(
            "/api/tools/execute",
            json={
                "tool_name": "create_note",
                "arguments": {"title": "Buy milk", "content": "2L"},
                "confirmed": True,
            },
        )
        assert confirmed.status_code == 200
        assert confirmed.json()["status"] == "executed"
        assert "<untrusted_tool_output" in confirmed.json()["sanitized"]

        # Deny policy blocks execution
        client.put("/api/tools/list_notes/permission", json={"permission": "deny"})
        denied = client.post("/api/tools/execute", json={"tool_name": "list_notes", "arguments": {}})
        assert denied.status_code == 403

        # Path traversal blocked
        traversal = client.post(
            "/api/tools/execute",
            json={
                "tool_name": "search_local_files",
                "arguments": {"subdir": "../.."},
                "confirmed": True,
            },
        )
        assert traversal.status_code == 403

        # History logged
        hist = client.get("/api/tools/history").json()
        assert len(hist) >= 2
