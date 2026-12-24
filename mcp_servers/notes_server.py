"""Standalone MCP server for Aika local notes and reminders (requires `mcp` package)."""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

DB_PATH = Path(__file__).resolve().parents[1] / "data" / "aika.db"


def create_server():
    from mcp.server.fastmcp import FastMCP

    mcp = FastMCP("aika-notes")

    @mcp.tool()
    def create_note(title: str, content: str, is_reminder: bool = False) -> dict[str, object]:
        """Save a local note or reminder in Aika's SQLite database."""
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        note_id = str(uuid4())
        now = datetime.now(timezone.utc).isoformat()
        with sqlite3.connect(str(DB_PATH)) as conn:
            conn.execute(
                "INSERT INTO notes (id, title, content, is_reminder, created_at) VALUES (?, ?, ?, ?, ?)",
                (note_id, title, content, int(is_reminder), now),
            )
            conn.commit()
        return {"id": note_id, "title": title, "is_reminder": is_reminder}

    @mcp.tool()
    def list_notes(limit: int = 20) -> list[dict[str, object]]:
        """List recent local notes and reminders."""
        if not DB_PATH.exists():
            return []
        with sqlite3.connect(str(DB_PATH)) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT id, title, content, is_reminder, created_at FROM notes ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]

    return mcp


if __name__ == "__main__":
    create_server().run()
