from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import chat, conversations, health, knowledge, lab, memory, settings as settings_api, tools, ws_voice
from app.config import settings
from app.core.audio.asr_base import ASRAdapter
from app.core.audio.asr_whisper import FasterWhisperAdapter
from app.core.hardware import detect_hardware
from app.core.llm.llm_base import LLMAdapter
from app.core.llm.ollama import OllamaAdapter
from app.core.mcp.registry import LocalToolExecutor
from app.core.rag.embeddings import EmbeddingAdapter, create_default_embedder
from app.core.rag.vector_store import VectorKnowledgeStore
from app.core.tts.kokoro import KokoroTTSAdapter
from app.core.tts.tts_base import TTSAdapter
from app.db.database import init_db


def create_app(
    db_path: Path | None = None,
    llm_adapter: LLMAdapter | None = None,
    asr_adapter: ASRAdapter | None = None,
    tts_adapter: TTSAdapter | None = None,
    embedder: EmbeddingAdapter | None = None,
    allowed_root: Path | None = None,
    asr_registry: dict[str, ASRAdapter] | None = None,
) -> FastAPI:
    """Create and configure the Aika FastAPI application."""
    hw = detect_hardware()
    resolved_db = db_path or settings.resolved_db_path
    resolved_llm = llm_adapter or OllamaAdapter(settings.ollama_base_url)
    resolved_asr = asr_adapter or FasterWhisperAdapter(
        model_size="small", device=hw.device, compute_type=hw.asr_compute_type
    )
    resolved_tts = tts_adapter or KokoroTTSAdapter()
    resolved_embedder = embedder or create_default_embedder()
    knowledge_store = VectorKnowledgeStore(resolved_db, resolved_embedder)
    workspace_root = allowed_root or Path(__file__).resolve().parents[2]
    tool_executor = LocalToolExecutor(resolved_db, knowledge_store, workspace_root)
    resolved_asr_registry = asr_registry or {
        "faster-whisper-tiny-int8": FasterWhisperAdapter(
            model_size="tiny", device=hw.device, compute_type=hw.asr_compute_type
        ),
        "faster-whisper-small-int8": resolved_asr,
        "faster-whisper-medium-int8": FasterWhisperAdapter(
            model_size="medium", device=hw.device, compute_type=hw.asr_compute_type
        ),
    }

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        settings.apply_offline_env()
        await init_db(resolved_db)
        app.state.db_path = resolved_db
        app.state.llm_adapter = resolved_llm
        app.state.asr_adapter = resolved_asr
        app.state.tts_adapter = resolved_tts
        app.state.knowledge_store = knowledge_store
        app.state.tool_executor = tool_executor
        app.state.asr_registry = resolved_asr_registry
        yield

    app = FastAPI(title="Aika API", version="0.1.0", lifespan=lifespan)
    app.state.db_path = resolved_db
    app.state.llm_adapter = resolved_llm
    app.state.asr_adapter = resolved_asr
    app.state.tts_adapter = resolved_tts
    app.state.knowledge_store = knowledge_store
    app.state.tool_executor = tool_executor
    app.state.asr_registry = resolved_asr_registry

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
    app.include_router(knowledge.router)
    app.include_router(lab.router)
    app.include_router(memory.router)
    app.include_router(tools.router)
    app.include_router(chat.router)
    app.include_router(ws_voice.router)
    return app


app = create_app()
