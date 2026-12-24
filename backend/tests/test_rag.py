from __future__ import annotations

from collections.abc import AsyncIterator
from pathlib import Path

from fastapi.testclient import TestClient

from app.core.llm.llm_base import ChatMessage, LLMAdapter
from app.core.rag.embeddings import HashingEmbedder
from app.core.rag.ingest import chunk_text
from app.main import create_app


class CaptureRAGLLMAdapter(LLMAdapter):
    def __init__(self) -> None:
        self.last_system_prompt = ""

    async def health_check(self) -> dict[str, object]:
        return {"available": True, "runtime": "fake", "models": ["qwen2.5:3b"]}

    async def stream_chat(self, messages: list[ChatMessage], model: str) -> AsyncIterator[str]:
        self.last_system_prompt = messages[0].content
        yield "Based on your lecture notes, photosynthesis converts light into chemical energy."


def test_chunk_text_splits_and_overlaps() -> None:
    text = " ".join(f"word{i}" for i in range(200))
    chunks = chunk_text(text, chunk_size=120, overlap=20)
    assert len(chunks) > 1
    assert all(len(c) <= 120 for c in chunks)


def test_knowledge_upload_search_rag_and_delete(tmp_path: Path) -> None:
    llm = CaptureRAGLLMAdapter()
    app = create_app(
        db_path=tmp_path / "rag.db",
        llm_adapter=llm,
        embedder=HashingEmbedder(dim=128),
    )
    with TestClient(app) as client:
        content = b"Lecture 1: Photosynthesis converts sunlight into chemical energy in chloroplasts."
        up = client.post(
            "/api/knowledge/upload",
            files={"file": ("biology_notes.md", content, "text/markdown")},
        )
        assert up.status_code == 201
        doc = up.json()
        assert doc["filename"] == "biology_notes.md"
        assert doc["chunk_count"] >= 1

        # List
        docs = client.get("/api/knowledge").json()
        assert len(docs) == 1

        # Search
        hits = client.get("/api/knowledge/search", params={"q": "photosynthesis chloroplasts"}).json()
        assert len(hits) >= 1
        assert hits[0]["filename"] == "biology_notes.md"

        # Chat with RAG injection + untrusted delimiter
        chat_res = client.post(
            "/api/chat/stream",
            json={"message": "Explain photosynthesis from my notes", "use_knowledge": True},
        )
        assert chat_res.status_code == 200
        assert "<untrusted_document_context" in llm.last_system_prompt
        assert "biology_notes.md" in chat_res.text

        # Delete removes doc and chunks
        del_res = client.delete(f"/api/knowledge/{doc['id']}")
        assert del_res.status_code == 200
        assert client.get("/api/knowledge").json() == []
        assert (
            client.get("/api/knowledge/search", params={"q": "photosynthesis"}).json() == []
        )
