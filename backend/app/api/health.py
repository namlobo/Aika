from __future__ import annotations

from dataclasses import asdict
import platform

from fastapi import APIRouter, Request

from app.config import settings
from app.core.hardware import detect_hardware

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health")
async def health_check(request: Request) -> dict[str, object]:
    llm_status = await request.app.state.llm_adapter.health_check()
    asr_status = await request.app.state.asr_adapter.health_check()
    tts_status = await request.app.state.tts_adapter.health_check()
    return {
        "status": "ok",
        "app": settings.app_name,
        "offline_mode": settings.offline_mode,
        "python_version": platform.python_version(),
        "hardware": asdict(detect_hardware()),
        "llm": llm_status,
        "asr": asr_status,
        "tts": tts_status,
    }
