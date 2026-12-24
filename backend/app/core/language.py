from __future__ import annotations

import unicodedata
from typing import Literal

from pydantic import BaseModel

from app.config import MODEL_REGISTRY


class LanguageCapability(BaseModel):
    code: str
    name: str
    native_name: str
    support_level: Literal["supported", "partial", "experimental"]
    asr_support: bool
    llm_support: bool
    tts_support: bool
    notes: str


_LANGUAGE_DEFS: list[dict[str, str]] = [
    {
        "code": "en-IN",
        "base": "en",
        "name": "English (India)",
        "native_name": "English",
        "notes": "Full ASR, LLM, and local TTS support.",
    },
    {
        "code": "hi-IN",
        "base": "hi",
        "name": "Hindi + English",
        "native_name": "हिन्दी",
        "notes": "Strong ASR, LLM, and Hindi TTS support including Hinglish code-switching.",
    },
    {
        "code": "kn-IN",
        "base": "kn",
        "name": "Kannada + English",
        "native_name": "ಕನ್ನಡ",
        "notes": "ASR & LLM supported; local TTS falls back to English/text unless a Kannada TTS adapter is added.",
    },
    {
        "code": "kok-IN",
        "base": "kok",
        "name": "Konkani + English",
        "native_name": "कोंकणी",
        "notes": "Experimental: Whisper lacks a dedicated Konkani code; auto-detect + clarification is used.",
    },
    {
        "code": "ta-IN",
        "base": "ta",
        "name": "Tamil + English",
        "native_name": "தமிழ்",
        "notes": "ASR & LLM supported; local TTS voice support is pending.",
    },
    {
        "code": "te-IN",
        "base": "te",
        "name": "Telugu + English",
        "native_name": "తెలుగు",
        "notes": "ASR & LLM supported; local TTS voice support is pending.",
    },
    {
        "code": "mr-IN",
        "base": "mr",
        "name": "Marathi + English",
        "native_name": "मराठी",
        "notes": "ASR & LLM supported; local TTS voice support is pending.",
    },
    {
        "code": "bn-IN",
        "base": "bn",
        "name": "Bengali + English",
        "native_name": "বাংলা",
        "notes": "ASR & LLM supported; local TTS voice support is pending.",
    },
]


def get_language_capabilities(llm_model_id: str = "qwen2.5:3b") -> list[LanguageCapability]:
    """Compute honest language support levels from active local model capabilities."""
    asr_langs = set()
    tts_langs = set()
    llm_langs = set()

    for m in MODEL_REGISTRY:
        if m.kind == "asr":
            asr_langs.update(m.supported_languages)
        elif m.kind == "tts":
            tts_langs.update(m.supported_languages)
        elif m.kind == "llm" and m.id == llm_model_id:
            llm_langs.update(m.supported_languages)

    if not llm_langs:
        for m in MODEL_REGISTRY:
            if m.kind == "llm":
                llm_langs.update(m.supported_languages)
                break

    result: list[LanguageCapability] = []
    for entry in _LANGUAGE_DEFS:
        base = entry["base"]
        asr_ok = base in asr_langs
        llm_ok = base in llm_langs
        tts_ok = base in tts_langs
        if asr_ok and llm_ok and tts_ok:
            level: Literal["supported", "partial", "experimental"] = "supported"
        elif asr_ok or llm_ok:
            level = "partial"
        else:
            level = "experimental"

        result.append(
            LanguageCapability(
                code=entry["code"],
                name=entry["name"],
                native_name=entry["native_name"],
                support_level=level,
                asr_support=asr_ok,
                llm_support=llm_ok,
                tts_support=tts_ok,
                notes=entry["notes"],
            )
        )
    return result


_SCRIPT_PREFIXES = (
    ("DEVANAGARI", "Devanagari"),
    ("KANNADA", "Kannada"),
    ("TAMIL", "Tamil"),
    ("TELUGU", "Telugu"),
    ("BENGALI", "Bengali"),
    ("GUJARATI", "Gujarati"),
    ("MALAYALAM", "Malayalam"),
    ("GURMUKHI", "Gurmukhi"),
    ("LATIN", "Latin"),
)


def detect_scripts(text: str) -> list[str]:
    """Detect Unicode scripts present in text to identify code-switching."""
    found: list[str] = []
    seen: set[str] = set()
    for ch in text:
        if not ch.isalpha():
            continue
        name = unicodedata.name(ch, "")
        for prefix, label in _SCRIPT_PREFIXES:
            if name.startswith(prefix) and label not in seen:
                seen.add(label)
                found.append(label)
                break
    return found


def build_uncertainty_note(uncertain_spans: list[str]) -> str:
    """Format uncertain ASR segments for the LLM to clarify politely."""
    cleaned = [s.strip() for s in uncertain_spans if s.strip()]
    if not cleaned:
        return ""
    joined = ", ".join(f'"{s}"' for s in cleaned[:5])
    return (
        f"Note: Speech recognition had low confidence on these spans: {joined}. "
        "If the meaning is unclear, ask the user a brief clarifying question instead of guessing."
    )
