from __future__ import annotations

import json
from collections.abc import AsyncIterator

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from app.config import settings
from app.core.language import detect_scripts
from app.core.llm.llm_base import ChatMessage, ModelUnavailableError, build_system_prompt
from app.core.rag.vector_store import wrap_rag_context
from app.db.database import get_connection
from app.db.models import ConversationRepo, SettingsRepo

router = APIRouter(prefix="/api/chat", tags=["chat"])


class ChatRequest(BaseModel):
    conversation_id: str | None = None
    message: str
    language: str | None = None
    code_switch_mode: str | None = None
    model: str | None = None
    use_knowledge: bool = True


@router.post("/stream")
async def stream_chat(payload: ChatRequest, request: Request) -> StreamingResponse:
    text = payload.message.strip()
    if not text:
        raise HTTPException(status_code=400, detail="Message cannot be empty")

    db_path = request.app.state.db_path
    conv_repo = ConversationRepo(db_path)
    settings_repo = SettingsRepo(db_path)
    stored_settings = await settings_repo.get_all()

    language = payload.language or stored_settings.get("default_language", settings.default_language)
    code_switch_mode = payload.code_switch_mode or stored_settings.get(
        "code_switch_mode", settings.code_switch_mode
    )
    model = payload.model or stored_settings.get("default_llm_model", settings.default_llm_model)

    if payload.conversation_id:
        conv = await conv_repo.get_conversation(payload.conversation_id)
        if conv is None:
            raise HTTPException(status_code=404, detail="Conversation not found")
        conversation_id = conv.id
        history = [ChatMessage(role=m.role, content=m.content) for m in conv.messages[-20:]]
    else:
        title = text[:48] + ("..." if len(text) > 48 else "")
        created = await conv_repo.create_conversation(title=title, language=language)
        conversation_id = created.id
        history = []

    await conv_repo.add_message(conversation_id, "user", text, language=language)

    detected_scripts = detect_scripts(text)
    retrieved_chunks = (
        await request.app.state.knowledge_store.search(text, top_k=3)
        if payload.use_knowledge
        else []
    )
    rag_context = wrap_rag_context(retrieved_chunks)
    system_content = build_system_prompt(
        language, code_switch_mode, detected_scripts=detected_scripts
    )
    conn = await get_connection(db_path)
    try:
        mem_cur = await conn.execute(
            "SELECT content FROM memories WHERE approved = 1 ORDER BY updated_at DESC LIMIT 10"
        )
        mem_rows = [r["content"] for r in await mem_cur.fetchall()]
    finally:
        await conn.close()
    if mem_rows:
        mem_block = "User-approved memories:\n" + "\n".join(f"- {m}" for m in mem_rows)
        system_content = f"{system_content}\n\n{mem_block}"
    if rag_context:
        system_content = f"{system_content}\n\n{rag_context}"

    llm_messages = [
        ChatMessage(role="system", content=system_content),
        *history,
        ChatMessage(role="user", content=text),
    ]
    llm_adapter = request.app.state.llm_adapter
    sources_payload = [
        {
            "filename": c.filename,
            "chunk_index": c.chunk_index,
            "score": c.score,
            "excerpt": c.content[:180],
        }
        for c in retrieved_chunks
    ]

    async def event_stream() -> AsyncIterator[str]:
        yield f"data: {json.dumps({'type': 'meta', 'conversation_id': conversation_id, 'model': model, 'sources': sources_payload})}\n\n"
        chunks: list[str] = []
        try:
            async for delta in llm_adapter.stream_chat(llm_messages, model=model):
                chunks.append(delta)
                yield f"data: {json.dumps({'type': 'delta', 'content': delta})}\n\n"
            full_reply = "".join(chunks)
            if full_reply:
                await conv_repo.add_message(conversation_id, "assistant", full_reply, language=language)
            yield f"data: {json.dumps({'type': 'done', 'conversation_id': conversation_id})}\n\n"
        except ModelUnavailableError as exc:
            yield f"data: {json.dumps({'type': 'error', 'code': 'MODEL_UNAVAILABLE', 'message': str(exc)})}\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")
