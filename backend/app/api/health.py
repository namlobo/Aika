from __future__ import annotations

import platform

from fastapi import APIRouter, Request

from app.config import settings

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health")
async def health_check(request: Request) -> dict[str, object]:
    llm_adapter = request.app.state.llm_adapter
    llm_status = await llm_adapter.health_check()
    return {
        "status": "ok",
        "app": settings.app_name,
        "offline_mode": settings.offline_mode,
        "python_version": platform.python_version(),
        "llm": llm_status,
    }
