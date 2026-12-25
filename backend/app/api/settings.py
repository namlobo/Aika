from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Request
from pydantic import BaseModel

from app.config import MODEL_REGISTRY, ModelCapability, settings
from app.core.language import LanguageCapability, get_language_capabilities
from app.db.database import get_connection
from app.db.models import ConversationRepo, SettingsRepo

router = APIRouter(prefix="/api", tags=["settings"])


class SettingsPayload(BaseModel):
    default_language: str
    code_switch_mode: Literal["auto_preserve", "prefer_regional", "prefer_english"]
    default_llm_model: str
    offline_mode: bool
    save_raw_audio: bool


class SettingsUpdate(BaseModel):
    default_language: str | None = None
    code_switch_mode: Literal["auto_preserve", "prefer_regional", "prefer_english"] | None = None
    default_llm_model: str | None = None
    offline_mode: bool | None = None
    save_raw_audio: bool | None = None


def _build_settings_response(stored: dict[str, str]) -> SettingsPayload:
    return SettingsPayload(
        default_language=stored.get("default_language", settings.default_language),
        code_switch_mode=stored.get("code_switch_mode", settings.code_switch_mode),  # type: ignore[arg-type]
        default_llm_model=stored.get("default_llm_model", settings.default_llm_model),
        offline_mode=stored.get("offline_mode", str(settings.offline_mode)).lower() == "true",
        save_raw_audio=stored.get("save_raw_audio", str(settings.save_raw_audio)).lower() == "true",
    )


@router.get("/settings", response_model=SettingsPayload)
async def get_settings(request: Request) -> SettingsPayload:
    repo = SettingsRepo(request.app.state.db_path)
    stored = await repo.get_all()
    return _build_settings_response(stored)


@router.put("/settings", response_model=SettingsPayload)
async def update_settings(payload: SettingsUpdate, request: Request) -> SettingsPayload:
    repo = SettingsRepo(request.app.state.db_path)
    updates: dict[str, str] = {}
    if payload.default_language is not None:
        updates["default_language"] = payload.default_language
        settings.default_language = payload.default_language
    if payload.code_switch_mode is not None:
        updates["code_switch_mode"] = payload.code_switch_mode
        settings.code_switch_mode = payload.code_switch_mode
    if payload.default_llm_model is not None:
        updates["default_llm_model"] = payload.default_llm_model
        settings.default_llm_model = payload.default_llm_model
    if payload.offline_mode is not None:
        updates["offline_mode"] = str(payload.offline_mode).lower()
        settings.offline_mode = payload.offline_mode
        settings.apply_offline_env()
    if payload.save_raw_audio is not None:
        updates["save_raw_audio"] = str(payload.save_raw_audio).lower()
        settings.save_raw_audio = payload.save_raw_audio

    if updates:
        await repo.set_many(updates)
    stored = await repo.get_all()
    return _build_settings_response(stored)


@router.get("/models", response_model=list[ModelCapability])
async def list_models() -> list[ModelCapability]:
    return MODEL_REGISTRY


@router.get("/languages", response_model=list[LanguageCapability])
async def list_languages(request: Request) -> list[LanguageCapability]:
    repo = SettingsRepo(request.app.state.db_path)
    stored = await repo.get_all()
    model_id = stored.get("default_llm_model", settings.default_llm_model)
    return get_language_capabilities(llm_model_id=model_id)


@router.delete("/data")
async def delete_all_user_data(request: Request) -> dict[str, object]:
    """Delete all local conversations, documents, memories, notes, and eval runs."""
    db_path = request.app.state.db_path
    conv_repo = ConversationRepo(db_path)
    deleted_conversations = await conv_repo.delete_all_conversations()

    conn = await get_connection(db_path)
    try:
        doc_cur = await conn.execute("DELETE FROM documents")
        mem_cur = await conn.execute("DELETE FROM memories")
        note_cur = await conn.execute("DELETE FROM notes")
        eval_cur = await conn.execute("DELETE FROM eval_runs")
        await conn.commit()
        return {
            "deleted_conversations": deleted_conversations,
            "deleted_documents": doc_cur.rowcount,
            "deleted_memories": mem_cur.rowcount,
            "deleted_notes": note_cur.rowcount,
            "deleted_eval_runs": eval_cur.rowcount,
        }
    finally:
        await conn.close()
