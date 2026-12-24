from __future__ import annotations

import os
from pathlib import Path
from typing import Literal

from pydantic import BaseModel
from pydantic_settings import BaseSettings, SettingsConfigDict


class ModelCapability(BaseModel):
    """Describes a local model's capabilities and known limitations."""

    id: str
    name: str
    kind: Literal["asr", "llm", "tts", "embedding"]
    runtime: str
    recommended_hardware: str
    supported_languages: list[str]
    limitations: str


MODEL_REGISTRY: list[ModelCapability] = [
    ModelCapability(
        id="qwen2.5:3b",
        name="Qwen 2.5 (3B, Q4_K_M)",
        kind="llm",
        runtime="ollama",
        recommended_hardware="CPU (8GB+ RAM) or GPU",
        supported_languages=["en", "hi", "ta", "te", "kn", "bn", "mr"],
        limitations="Compact 3B model; strong for English/Hindi and basic code-switching, limited fluency in low-resource regional dialects.",
    ),
    ModelCapability(
        id="qwen2.5:7b",
        name="Qwen 2.5 (7B, Q4_K_M)",
        kind="llm",
        runtime="ollama",
        recommended_hardware="CPU (16GB+ RAM) or 6GB+ VRAM GPU",
        supported_languages=["en", "hi", "ta", "te", "kn", "bn", "mr", "gu"],
        limitations="Better multilingual & code-switching quality than 3B, slower on CPU.",
    ),
    ModelCapability(
        id="faster-whisper-small-int8",
        name="Faster-Whisper Small (int8)",
        kind="asr",
        runtime="faster-whisper",
        recommended_hardware="CPU (int8) or GPU",
        supported_languages=["en", "hi", "ta", "te", "kn", "ml", "mr", "bn", "gu", "pa", "ur"],
        limitations="Phase 2. Good CPU speed; accuracy drops on heavy regional accents, Konkani, or rapid mid-sentence code-switching.",
    ),
    ModelCapability(
        id="kokoro-onnx-v1",
        name="Kokoro ONNX v1",
        kind="tts",
        runtime="kokoro-onnx",
        recommended_hardware="CPU",
        supported_languages=["en", "hi"],
        limitations="Phase 2. Fast local CPU synthesis for English and Hindi; additional Indian-language TTS voices require pluggable adapters.",
    ),
]


class Settings(BaseSettings):
    """Application settings loaded from environment or defaults."""

    model_config = SettingsConfigDict(env_prefix="AIKA_", env_file=".env", extra="ignore")

    app_name: str = "Aika"
    data_dir: Path = Path(__file__).resolve().parents[2] / "data"
    db_path: Path | None = None
    offline_mode: bool = False
    ollama_base_url: str = "http://127.0.0.1:11434"
    default_llm_model: str = "qwen2.5:3b"
    default_language: str = "en-IN"
    code_switch_mode: Literal["auto_preserve", "prefer_regional", "prefer_english"] = "auto_preserve"
    save_raw_audio: bool = False
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    @property
    def resolved_db_path(self) -> Path:
        return self.db_path if self.db_path is not None else self.data_dir / "aika.db"

    def apply_offline_env(self) -> None:
        """Enforce offline environment flags when strict offline mode is active."""
        if self.offline_mode:
            os.environ["HF_HUB_OFFLINE"] = "1"
            os.environ["TRANSFORMERS_OFFLINE"] = "1"
        else:
            os.environ.pop("HF_HUB_OFFLINE", None)
            os.environ.pop("TRANSFORMERS_OFFLINE", None)


settings = Settings()
