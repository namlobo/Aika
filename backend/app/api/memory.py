from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from app.db.database import get_connection

router = APIRouter(prefix="/api/memory", tags=["memory"])


class MemoryItem(BaseModel):
    id: str
    content: str
    category: str
    approved: bool
    source_conversation_id: str | None = None
    created_at: str
    updated_at: str


class CreateMemoryRequest(BaseModel):
    content: str
    category: str = "fact"
    approved: bool = True
    source_conversation_id: str | None = None


class UpdateMemoryRequest(BaseModel):
    content: str | None = None
    category: str | None = None
    approved: bool | None = None


@router.get("", response_model=list[MemoryItem])
async def list_memories(request: Request) -> list[MemoryItem]:
    conn = await get_connection(request.app.state.db_path)
    try:
        cur = await conn.execute("SELECT * FROM memories ORDER BY updated_at DESC")
        rows = await cur.fetchall()
        return [
            MemoryItem(
                id=r["id"],
                content=r["content"],
                category=r["category"],
                approved=bool(r["approved"]),
                source_conversation_id=r["source_conversation_id"],
                created_at=r["created_at"],
                updated_at=r["updated_at"],
            )
            for r in rows
        ]
    finally:
        await conn.close()


@router.post("", response_model=MemoryItem, status_code=201)
async def create_memory(payload: CreateMemoryRequest, request: Request) -> MemoryItem:
    text = payload.content.strip()
    if not text:
        raise HTTPException(status_code=400, detail="Memory content cannot be empty")
    now = datetime.now(timezone.utc).isoformat()
    item = MemoryItem(
        id=str(uuid4()),
        content=text,
        category=payload.category,
        approved=payload.approved,
        source_conversation_id=payload.source_conversation_id,
        created_at=now,
        updated_at=now,
    )
    conn = await get_connection(request.app.state.db_path)
    try:
        await conn.execute(
            """
            INSERT INTO memories (id, content, category, approved, source_conversation_id, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                item.id,
                item.content,
                item.category,
                int(item.approved),
                item.source_conversation_id,
                item.created_at,
                item.updated_at,
            ),
        )
        await conn.commit()
        return item
    finally:
        await conn.close()


@router.patch("/{memory_id}", response_model=MemoryItem)
async def update_memory(memory_id: str, payload: UpdateMemoryRequest, request: Request) -> MemoryItem:
    conn = await get_connection(request.app.state.db_path)
    try:
        cur = await conn.execute("SELECT * FROM memories WHERE id = ?", (memory_id,))
        row = await cur.fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Memory not found")

        content = payload.content.strip() if payload.content is not None else row["content"]
        category = payload.category if payload.category is not None else row["category"]
        approved = int(payload.approved) if payload.approved is not None else row["approved"]
        now = datetime.now(timezone.utc).isoformat()

        await conn.execute(
            "UPDATE memories SET content = ?, category = ?, approved = ?, updated_at = ? WHERE id = ?",
            (content, category, approved, now, memory_id),
        )
        await conn.commit()
        return MemoryItem(
            id=memory_id,
            content=content,
            category=category,
            approved=bool(approved),
            source_conversation_id=row["source_conversation_id"],
            created_at=row["created_at"],
            updated_at=now,
        )
    finally:
        await conn.close()


@router.delete("/{memory_id}")
async def delete_memory(memory_id: str, request: Request) -> dict[str, bool]:
    conn = await get_connection(request.app.state.db_path)
    try:
        cur = await conn.execute("DELETE FROM memories WHERE id = ?", (memory_id,))
        await conn.commit()
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Memory not found")
        return {"deleted": True}
    finally:
        await conn.close()
