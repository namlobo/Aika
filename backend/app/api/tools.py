from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from app.core.mcp.permissions import (
    PermissionLevel,
    ToolConfirmationRequiredError,
    ToolPermissionDeniedError,
)
from app.core.mcp.registry import BUILTIN_TOOLS

router = APIRouter(prefix="/api/tools", tags=["tools"])


class UpdatePermissionRequest(BaseModel):
    permission: PermissionLevel


class ExecuteToolRequest(BaseModel):
    tool_name: str
    arguments: dict[str, Any] = {}
    confirmed: bool = False


@router.get("")
async def list_tools(request: Request) -> list[dict[str, object]]:
    executor = request.app.state.tool_executor
    items: list[dict[str, object]] = []
    for tool in BUILTIN_TOOLS:
        perm = await executor.permissions.get_permission(tool.name)
        items.append(
            {
                "name": tool.name,
                "server": tool.server,
                "description": tool.description,
                "sensitive": tool.sensitive,
                "permission": perm,
            }
        )
    return items


@router.put("/{tool_name}/permission")
async def update_permission(
    tool_name: str, payload: UpdatePermissionRequest, request: Request
) -> dict[str, str]:
    executor = request.app.state.tool_executor
    try:
        await executor.permissions.set_permission(tool_name, payload.permission)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"tool_name": tool_name, "permission": payload.permission}


@router.post("/execute")
async def execute_tool(payload: ExecuteToolRequest, request: Request) -> dict[str, object]:
    executor = request.app.state.tool_executor
    try:
        return await executor.execute(
            payload.tool_name, payload.arguments, confirmed=payload.confirmed
        )
    except ToolConfirmationRequiredError as exc:
        return {
            "tool_name": payload.tool_name,
            "status": "confirmation_required",
            "message": str(exc),
        }
    except ToolPermissionDeniedError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/history")
async def tool_history(request: Request) -> list[dict[str, object]]:
    executor = request.app.state.tool_executor
    return await executor.permissions.list_history()
