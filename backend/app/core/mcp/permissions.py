from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal
from uuid import uuid4

from app.db.database import get_connection

PermissionLevel = Literal["allow", "ask", "deny"]


@dataclass(frozen=True)
class ToolDefinition:
    name: str
    server: str
    description: str
    sensitive: bool
    default_permission: PermissionLevel


class ToolPermissionDeniedError(PermissionError):
    """Raised when a tool is denied by user policy."""


class ToolConfirmationRequiredError(PermissionError):
    """Raised when a tool requires explicit user confirmation before running."""


class ToolPermissionManager:
    """Manages per-tool permissions and execution audit logs in SQLite."""

    def __init__(self, db_path: Path, tools: list[ToolDefinition]) -> None:
        self.db_path = db_path
        self.tools = {t.name: t for t in tools}

    async def get_permission(self, tool_name: str) -> PermissionLevel:
        tool = self.tools.get(tool_name)
        if tool is None:
            raise ValueError(f"Unknown tool: {tool_name}")

        conn = await get_connection(self.db_path)
        try:
            cur = await conn.execute(
                "SELECT permission FROM tool_permissions WHERE tool_name = ?",
                (tool_name,),
            )
            row = await cur.fetchone()
            if row is not None:
                return row["permission"]  # type: ignore[return-value]
            return tool.default_permission
        finally:
            await conn.close()

    async def set_permission(self, tool_name: str, permission: PermissionLevel) -> None:
        if tool_name not in self.tools:
            raise ValueError(f"Unknown tool: {tool_name}")
        now = datetime.now(timezone.utc).isoformat()
        conn = await get_connection(self.db_path)
        try:
            await conn.execute(
                """
                INSERT INTO tool_permissions (tool_name, permission, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(tool_name) DO UPDATE SET
                    permission = excluded.permission,
                    updated_at = excluded.updated_at
                """,
                (tool_name, permission, now),
            )
            await conn.commit()
        finally:
            await conn.close()

    async def check_and_enforce(self, tool_name: str, confirmed: bool = False) -> None:
        perm = await self.get_permission(tool_name)
        if perm == "deny":
            await self.log_execution(tool_name, {}, "denied", "Blocked by user permission policy")
            raise ToolPermissionDeniedError(f"Tool '{tool_name}' is denied by policy.")
        if perm == "ask" and not confirmed:
            raise ToolConfirmationRequiredError(
                f"Tool '{tool_name}' requires explicit user confirmation."
            )

    async def log_execution(
        self,
        tool_name: str,
        arguments: dict[str, object],
        status: str,
        result_preview: str,
    ) -> None:
        now = datetime.now(timezone.utc).isoformat()
        conn = await get_connection(self.db_path)
        try:
            await conn.execute(
                """
                INSERT INTO tool_executions (id, tool_name, arguments_json, status, result_preview, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    str(uuid4()),
                    tool_name,
                    json.dumps(arguments),
                    status,
                    result_preview[:500],
                    now,
                ),
            )
            await conn.commit()
        finally:
            await conn.close()

    async def list_history(self, limit: int = 50) -> list[dict[str, object]]:
        conn = await get_connection(self.db_path)
        try:
            cur = await conn.execute(
                "SELECT * FROM tool_executions ORDER BY created_at DESC LIMIT ?",
                (limit,),
            )
            rows = await cur.fetchall()
            return [dict(r) for r in rows]
        finally:
            await conn.close()
