from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel

from app.db.models import Conversation, ConversationDetail, ConversationRepo

router = APIRouter(prefix="/api/conversations", tags=["conversations"])


class CreateConversationRequest(BaseModel):
    title: str = "New Conversation"
    language: str = "en-IN"


class UpdateConversationRequest(BaseModel):
    title: str


@router.get("", response_model=list[Conversation])
async def list_conversations(request: Request, q: str | None = Query(default=None)) -> list[Conversation]:
    repo = ConversationRepo(request.app.state.db_path)
    return await repo.list_conversations(query=q)


@router.post("", response_model=Conversation, status_code=201)
async def create_conversation(payload: CreateConversationRequest, request: Request) -> Conversation:
    repo = ConversationRepo(request.app.state.db_path)
    return await repo.create_conversation(title=payload.title, language=payload.language)


@router.get("/{conversation_id}", response_model=ConversationDetail)
async def get_conversation(conversation_id: str, request: Request) -> ConversationDetail:
    repo = ConversationRepo(request.app.state.db_path)
    conv = await repo.get_conversation(conversation_id)
    if conv is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return conv


@router.patch("/{conversation_id}")
async def rename_conversation(
    conversation_id: str, payload: UpdateConversationRequest, request: Request
) -> dict[str, bool]:
    repo = ConversationRepo(request.app.state.db_path)
    updated = await repo.update_title(conversation_id, payload.title)
    if not updated:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return {"updated": True}


@router.delete("/{conversation_id}")
async def delete_conversation(conversation_id: str, request: Request) -> dict[str, bool]:
    repo = ConversationRepo(request.app.state.db_path)
    deleted = await repo.delete_conversation(conversation_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return {"deleted": True}
