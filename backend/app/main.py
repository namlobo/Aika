from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import chat, conversations, health, settings as settings_api
from app.config import settings
from app.core.llm.llm_base import LLMAdapter
from app.core.llm.ollama import OllamaAdapter
from app.db.database import init_db


def create_app(
    db_path: Path | None = None,
    llm_adapter: LLMAdapter | None = None,
) -> FastAPI:
    """Create and configure the Aika FastAPI application."""
    resolved_db = db_path or settings.resolved_db_path

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        settings.apply_offline_env()
        await init_db(resolved_db)
        app.state.db_path = resolved_db
        app.state.llm_adapter = llm_adapter or OllamaAdapter(settings.ollama_base_url)
        yield

    app = FastAPI(title="Aika API", version="0.1.0", lifespan=lifespan)
    app.state.db_path = resolved_db
    app.state.llm_adapter = llm_adapter or OllamaAdapter(settings.ollama_base_url)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health.router)
    app.include_router(settings_api.router)
    app.include_router(conversations.router)
    app.include_router(chat.router)
    return app


app = create_app()
