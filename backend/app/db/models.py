from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel

from app.db.database import get_connection


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class Conversation(BaseModel):
    id: str
    title: str
    language: str
    created_at: str
    updated_at: str


class Message(BaseModel):
    id: str
    conversation_id: str
    role: Literal["user", "assistant", "system"]
    content: str
    language: str | None = None
    uncertain: bool = False
    created_at: str


class ConversationDetail(Conversation):
    messages: list[Message]


class ConversationRepo:
    """SQLite persistence for conversations and messages."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path

    async def create_conversation(self, title: str = "New Conversation", language: str = "en-IN") -> Conversation:
        now = utc_now_iso()
        conv = Conversation(
            id=str(uuid4()),
            title=title,
            language=language,
            created_at=now,
            updated_at=now,
        )
        conn = await get_connection(self.db_path)
        try:
            await conn.execute(
                "INSERT INTO conversations (id, title, language, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
                (conv.id, conv.title, conv.language, conv.created_at, conv.updated_at),
            )
            await conn.commit()
            return conv
        finally:
            await conn.close()

    async def list_conversations(self, query: str | None = None) -> list[Conversation]:
        conn = await get_connection(self.db_path)
        try:
            if query:
                like = f"%{query}%"
                cursor = await conn.execute(
                    """
                    SELECT DISTINCT c.* FROM conversations c
                    LEFT JOIN messages m ON m.conversation_id = c.id
                    WHERE c.title LIKE ? OR m.content LIKE ?
                    ORDER BY c.updated_at DESC
                    """,
                    (like, like),
                )
            else:
                cursor = await conn.execute("SELECT * FROM conversations ORDER BY updated_at DESC")
            rows = await cursor.fetchall()
            return [Conversation(**dict(row)) for row in rows]
        finally:
            await conn.close()

    async def get_conversation(self, conversation_id: str) -> ConversationDetail | None:
        conn = await get_connection(self.db_path)
        try:
            cur = await conn.execute("SELECT * FROM conversations WHERE id = ?", (conversation_id,))
            row = await cur.fetchone()
            if row is None:
                return None
            msg_cur = await conn.execute(
                "SELECT * FROM messages WHERE conversation_id = ? ORDER BY created_at ASC",
                (conversation_id,),
            )
            msg_rows = await msg_cur.fetchall()
            messages = [
                Message(
                    id=r["id"],
                    conversation_id=r["conversation_id"],
                    role=r["role"],
                    content=r["content"],
                    language=r["language"],
                    uncertain=bool(r["uncertain"]),
                    created_at=r["created_at"],
                )
                for r in msg_rows
            ]
            return ConversationDetail(**dict(row), messages=messages)
        finally:
            await conn.close()

    async def add_message(
        self,
        conversation_id: str,
        role: Literal["user", "assistant", "system"],
        content: str,
        language: str | None = None,
        uncertain: bool = False,
    ) -> Message:
        now = utc_now_iso()
        msg = Message(
            id=str(uuid4()),
            conversation_id=conversation_id,
            role=role,
            content=content,
            language=language,
            uncertain=uncertain,
            created_at=now,
        )
        conn = await get_connection(self.db_path)
        try:
            await conn.execute(
                """
                INSERT INTO messages (id, conversation_id, role, content, language, uncertain, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (msg.id, msg.conversation_id, msg.role, msg.content, msg.language, int(msg.uncertain), msg.created_at),
            )
            await conn.execute(
                "UPDATE conversations SET updated_at = ? WHERE id = ?",
                (now, conversation_id),
            )
            await conn.commit()
            return msg
        finally:
            await conn.close()

    async def update_title(self, conversation_id: str, title: str) -> bool:
        conn = await get_connection(self.db_path)
        try:
            cur = await conn.execute(
                "UPDATE conversations SET title = ?, updated_at = ? WHERE id = ?",
                (title, utc_now_iso(), conversation_id),
            )
            await conn.commit()
            return cur.rowcount > 0
        finally:
            await conn.close()

    async def delete_conversation(self, conversation_id: str) -> bool:
        conn = await get_connection(self.db_path)
        try:
            cur = await conn.execute("DELETE FROM conversations WHERE id = ?", (conversation_id,))
            await conn.commit()
            return cur.rowcount > 0
        finally:
            await conn.close()

    async def delete_all_conversations(self) -> int:
        conn = await get_connection(self.db_path)
        try:
            cur = await conn.execute("DELETE FROM conversations")
            await conn.commit()
            return cur.rowcount
        finally:
            await conn.close()


class SettingsRepo:
    """Key-value persistence for user preferences."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path

    async def get_all(self) -> dict[str, str]:
        conn = await get_connection(self.db_path)
        try:
            cur = await conn.execute("SELECT key, value FROM app_settings")
            rows = await cur.fetchall()
            return {r["key"]: r["value"] for r in rows}
        finally:
            await conn.close()

    async def set_many(self, values: dict[str, str]) -> None:
        now = utc_now_iso()
        conn = await get_connection(self.db_path)
        try:
            for k, v in values.items():
                await conn.execute(
                    """
                    INSERT INTO app_settings (key, value, updated_at)
                    VALUES (?, ?, ?)
                    ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
                    """,
                    (k, v, now),
                )
            await conn.commit()
        finally:
            await conn.close()
