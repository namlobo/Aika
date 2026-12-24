from __future__ import annotations

import asyncio
import contextlib
import json
import re
from typing import Any

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.config import settings
from app.core.audio.asr_base import ASRUnavailableError
from app.core.audio.vad import EnergyVAD
from app.core.language import build_uncertainty_note, detect_scripts
from app.core.llm.llm_base import ChatMessage, ModelUnavailableError, build_system_prompt
from app.core.rag.vector_store import wrap_rag_context
from app.core.tts.tts_base import TTSUnavailableError
from app.db.models import ConversationRepo, SettingsRepo

router = APIRouter(tags=["voice"])

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?।\n])\s+")


def _pop_complete_sentences(buffer: str) -> tuple[list[str], str]:
    """Split buffer into complete sentences plus trailing incomplete text."""
    parts = _SENTENCE_SPLIT_RE.split(buffer)
    if len(parts) <= 1:
        return [], buffer
    return [p.strip() for p in parts[:-1] if p.strip()], parts[-1]


@router.websocket("/ws/voice")
async def voice_websocket(websocket: WebSocket) -> None:
    await websocket.accept()

    db_path = websocket.app.state.db_path
    asr_adapter = websocket.app.state.asr_adapter
    llm_adapter = websocket.app.state.llm_adapter
    tts_adapter = websocket.app.state.tts_adapter

    vad = EnergyVAD()
    session_cfg: dict[str, Any] = {
        "conversation_id": None,
        "language": settings.default_language,
        "code_switch_mode": None,
        "model": settings.default_llm_model,
        "voice": None,
        "speed": 1.0,
    }
    active_turn_task: asyncio.Task[None] | None = None

    async def cancel_active_turn() -> None:
        nonlocal active_turn_task
        if active_turn_task and not active_turn_task.done():
            active_turn_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await active_turn_task
            active_turn_task = None

    async def run_turn(pcm16_audio: bytes) -> None:
        if not pcm16_audio:
            await websocket.send_json({"type": "state", "state": "idle"})
            return

        await websocket.send_json({"type": "state", "state": "processing"})
        language = str(session_cfg["language"])

        try:
            transcript = await asr_adapter.transcribe_pcm16(pcm16_audio, language=language)
        except ASRUnavailableError as exc:
            await websocket.send_json(
                {"type": "error", "code": "ASR_UNAVAILABLE", "message": str(exc)}
            )
            await websocket.send_json({"type": "state", "state": "idle"})
            return
        finally:
            # Ephemeral raw audio: drop reference immediately after transcription
            del pcm16_audio

        if not transcript.text:
            await websocket.send_json(
                {
                    "type": "transcript",
                    "text": "",
                    "language": transcript.language,
                    "confidence": transcript.confidence,
                    "uncertain": True,
                }
            )
            await websocket.send_json({"type": "state", "state": "idle"})
            return

        conv_repo = ConversationRepo(db_path)
        settings_repo = SettingsRepo(db_path)
        stored_settings = await settings_repo.get_all()
        code_switch_mode = str(
            session_cfg["code_switch_mode"]
            or stored_settings.get("code_switch_mode", settings.code_switch_mode)
        )
        model = str(session_cfg["model"] or stored_settings.get("default_llm_model", settings.default_llm_model))

        conv_id = session_cfg["conversation_id"]
        if conv_id:
            conv = await conv_repo.get_conversation(conv_id)
            if conv is None:
                created = await conv_repo.create_conversation(
                    title=transcript.text[:48], language=language
                )
                conv_id = created.id
                history: list[ChatMessage] = []
            else:
                history = [ChatMessage(role=m.role, content=m.content) for m in conv.messages[-20:]]
        else:
            title = transcript.text[:48] + ("..." if len(transcript.text) > 48 else "")
            created = await conv_repo.create_conversation(title=title, language=language)
            conv_id = created.id
            history = []

        session_cfg["conversation_id"] = conv_id

        await conv_repo.add_message(
            conv_id,
            "user",
            transcript.text,
            language=transcript.language,
            uncertain=transcript.uncertain,
        )

        await websocket.send_json(
            {
                "type": "transcript",
                "conversation_id": conv_id,
                "text": transcript.text,
                "language": transcript.language,
                "confidence": transcript.confidence,
                "uncertain": transcript.uncertain,
                "segments": [
                    {
                        "text": s.text,
                        "confidence": s.confidence,
                        "uncertain": s.uncertain,
                    }
                    for s in transcript.segments
                ],
            }
        )

        uncertain_spans = [s.text for s in transcript.segments if s.uncertain]
        uncertainty_note = build_uncertainty_note(uncertain_spans)
        detected_scripts = detect_scripts(transcript.text)
        retrieved_chunks = await websocket.app.state.knowledge_store.search(
            transcript.text, top_k=3
        )
        rag_context = wrap_rag_context(retrieved_chunks)
        system_content = build_system_prompt(
            language,
            code_switch_mode,
            uncertainty_note=uncertainty_note,
            detected_scripts=detected_scripts,
        )
        if rag_context:
            system_content = f"{system_content}\n\n{rag_context}"

        if retrieved_chunks:
            await websocket.send_json(
                {
                    "type": "sources",
                    "sources": [
                        {
                            "filename": c.filename,
                            "chunk_index": c.chunk_index,
                            "score": c.score,
                            "excerpt": c.content[:180],
                        }
                        for c in retrieved_chunks
                    ],
                }
            )

        llm_messages = [
            ChatMessage(role="system", content=system_content),
            *history,
            ChatMessage(role="user", content=transcript.text),
        ]

        full_reply_parts: list[str] = []
        sentence_buffer = ""
        tts_warned = False

        async def speak_sentence(sentence: str) -> None:
            nonlocal tts_warned
            try:
                wav_bytes = await tts_adapter.synthesize_wav(
                    sentence,
                    language=language,
                    voice=session_cfg["voice"],
                    speed=float(session_cfg["speed"]),
                )
                if wav_bytes:
                    await websocket.send_json({"type": "state", "state": "speaking"})
                    await websocket.send_json({"type": "tts_audio_meta", "bytes": len(wav_bytes)})
                    await websocket.send_bytes(wav_bytes)
            except TTSUnavailableError as exc:
                if not tts_warned:
                    tts_warned = True
                    await websocket.send_json({"type": "tts_warning", "message": str(exc)})

        try:
            async for delta in llm_adapter.stream_chat(llm_messages, model=model):
                full_reply_parts.append(delta)
                sentence_buffer += delta
                await websocket.send_json({"type": "llm_delta", "content": delta})

                completed, sentence_buffer = _pop_complete_sentences(sentence_buffer)
                for sentence in completed:
                    await speak_sentence(sentence)

            if sentence_buffer.strip():
                await speak_sentence(sentence_buffer.strip())

            full_reply = "".join(full_reply_parts).strip()
            if full_reply:
                await conv_repo.add_message(conv_id, "assistant", full_reply, language=language)

            await websocket.send_json({"type": "done", "conversation_id": conv_id})
            await websocket.send_json({"type": "state", "state": "idle"})
        except ModelUnavailableError as exc:
            await websocket.send_json(
                {"type": "error", "code": "MODEL_UNAVAILABLE", "message": str(exc)}
            )
            await websocket.send_json({"type": "state", "state": "idle"})

    try:
        while True:
            message = await websocket.receive()
            if message["type"] == "websocket.disconnect":
                break

            if message.get("bytes") is not None:
                event = vad.process_frame(message["bytes"])
                if event.state == "speech_start":
                    # Barge-in: user started speaking while assistant may be replying
                    await cancel_active_turn()
                    await websocket.send_json({"type": "state", "state": "listening"})
                elif event.state == "speech_end" and event.speech_audio:
                    await cancel_active_turn()
                    active_turn_task = asyncio.create_task(run_turn(event.speech_audio))

            elif message.get("text") is not None:
                data = json.loads(message["text"])
                msg_type = data.get("type")

                if msg_type == "start":
                    for key in ("conversation_id", "language", "code_switch_mode", "model", "voice", "speed"):
                        if key in data:
                            session_cfg[key] = data[key]
                    vad.reset()
                    await websocket.send_json({"type": "state", "state": "listening"})

                elif msg_type == "end_utterance":
                    audio = vad.flush()
                    if audio:
                        await cancel_active_turn()
                        active_turn_task = asyncio.create_task(run_turn(audio))
                    else:
                        await websocket.send_json({"type": "state", "state": "idle"})

                elif msg_type == "interrupt":
                    await cancel_active_turn()
                    vad.reset()
                    await websocket.send_json({"type": "interrupted"})
                    await websocket.send_json({"type": "state", "state": "idle"})
    except WebSocketDisconnect:
        pass
    finally:
        await cancel_active_turn()
