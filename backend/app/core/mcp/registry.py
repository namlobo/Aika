from __future__ import annotations

import json
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from app.core.mcp.permissions import ToolDefinition, ToolPermissionManager
from app.core.mcp.sanitizer import wrap_tool_output
from app.core.rag.vector_store import VectorKnowledgeStore
from app.db.database import get_connection

BUILTIN_TOOLS: list[ToolDefinition] = [
    ToolDefinition(
        name="search_knowledge",
        server="aika-knowledge",
        description="Search locally indexed documents and notes.",
        sensitive=False,
        default_permission="allow",
    ),
    ToolDefinition(
        name="list_notes",
        server="aika-notes",
        description="List saved local notes and reminders.",
        sensitive=False,
        default_permission="allow",
    ),
    ToolDefinition(
        name="create_note",
        server="aika-notes",
        description="Create a new local note or reminder.",
        sensitive=True,
        default_permission="ask",
    ),
    ToolDefinition(
        name="search_local_files",
        server="aika-files",
        description="Search filenames inside the scoped local workspace directory (read-only).",
        sensitive=True,
        default_permission="ask",
    ),
]


class LocalToolExecutor:
    """Executes local/MCP tools under explicit permission & path-safety checks."""

    def __init__(
        self,
        db_path: Path,
        knowledge_store: VectorKnowledgeStore,
        allowed_root: Path,
    ) -> None:
        self.db_path = db_path
        self.knowledge_store = knowledge_store
        self.allowed_root = allowed_root.resolve()
        self.permissions = ToolPermissionManager(db_path, BUILTIN_TOOLS)

    async def execute(
        self,
        tool_name: str,
        arguments: dict[str, Any],
        confirmed: bool = False,
    ) -> dict[str, object]:
        await self.permissions.check_and_enforce(tool_name, confirmed=confirmed)

        if tool_name == "search_knowledge":
            query = str(arguments.get("query", "")).strip()
            hits = await self.knowledge_store.search(query, top_k=4)
            raw_out = json.dumps([asdict(h) for h in hits], indent=2)

        elif tool_name == "list_notes":
            conn = await get_connection(self.db_path)
            try:
                cur = await conn.execute("SELECT * FROM notes ORDER BY created_at DESC LIMIT 20")
                rows = [dict(r) for r in await cur.fetchall()]
            finally:
                await conn.close()
            raw_out = json.dumps(rows, indent=2)

        elif tool_name == "create_note":
            title = str(arguments.get("title", "Untitled Note")).strip() or "Untitled Note"
            content = str(arguments.get("content", "")).strip()
            is_reminder = int(bool(arguments.get("is_reminder", False)))
            now = datetime.now(timezone.utc).isoformat()
            note_id = str(uuid4())
            conn = await get_connection(self.db_path)
            try:
                await conn.execute(
                    "INSERT INTO notes (id, title, content, is_reminder, created_at) VALUES (?, ?, ?, ?, ?)",
                    (note_id, title, content, is_reminder, now),
                )
                await conn.commit()
            finally:
                await conn.close()
            raw_out = json.dumps({"id": note_id, "title": title, "is_reminder": bool(is_reminder)})

        elif tool_name == "search_local_files":
            pattern = str(arguments.get("pattern", "*")).strip() or "*"
            subdir = str(arguments.get("subdir", "")).strip()
            target_dir = (self.allowed_root / subdir).resolve()
            if not target_dir.is_relative_to(self.allowed_root):
                raise PermissionError("Path traversal outside allowed workspace root is blocked.")
            matches = [
                str(p.relative_to(self.allowed_root))
                for p in target_dir.rglob(pattern)
                if p.is_file() and ".venv" not in p.parts and "node_modules" not in p.parts
            ][:25]
            raw_out = json.dumps({"matches": matches})

        else:
            raise ValueError(f"Unknown tool: {tool_name}")

        sanitized = wrap_tool_output(tool_name, raw_out)
        await self.permissions.log_execution(tool_name, arguments, "executed", raw_out)
        return {"tool_name": tool_name, "status": "executed", "output": raw_out, "sanitized": sanitized}
