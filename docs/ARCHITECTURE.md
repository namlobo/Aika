# Aika — Technical Architecture

## 1. System Overview

Aika is a local-first, voice-first AI assistant and speech intelligence platform built with a **React + TypeScript + Vite + Tailwind CSS** frontend and a **Python + FastAPI + AsyncIO + SQLite** backend.

```text
Browser (React + Web Audio API)
   │
   ├── REST / SSE (/api/chat/stream, /api/knowledge, /api/memory, /api/tools, /api/lab, /api/settings)
   └── WebSocket (/ws/voice)
          │
          ▼
FastAPI Backend (127.0.0.1:8000)
   ├── Audio / VAD: EnergyVAD (16kHz PCM16, barge-in detection)
   ├── ASR: FasterWhisperAdapter (CPU int8 / CUDA float16)
   ├── LLM: OllamaAdapter (127.0.0.1:11434, Qwen-family)
   ├── TTS: KokoroTTSAdapter (sentence-chunked WAV synthesis)
   ├── RAG: VectorKnowledgeStore (SQLite + Hashing/SentenceTransformer embeddings)
   ├── MCP: LocalToolExecutor (allow/ask/deny policy + audit log)
   └── Lab: WER/CER evaluation & JSON/CSV export
```

## 2. Streaming Voice Protocol (`/ws/voice`)

- **Client → Server:**
  - `{"type": "start", "conversation_id": ..., "language": "kn-IN", "code_switch_mode": "auto_preserve"}`
  - Binary frames: 16kHz mono 16-bit PCM audio.
  - `{"type": "end_utterance"}`: Flush VAD buffer and run ASR → LLM → TTS.
  - `{"type": "interrupt"}`: Cancel in-flight LLM/TTS tasks immediately.
- **Server → Client:**
  - `{"type": "state", "state": "listening" | "processing" | "speaking" | "idle"}`
  - `{"type": "transcript", "text": ..., "language": ..., "confidence": ..., "uncertain": ..., "segments": [...]}`
  - `{"type": "sources", "sources": [...]}`
  - `{"type": "llm_delta", "content": ...}`
  - `{"type": "tts_audio_meta", "bytes": ...}` followed by binary WAV chunk
  - `{"type": "done", "conversation_id": ...}`

## 3. API Endpoints

- `GET /api/health` — Backend status, hardware profile (`cpu`/`cuda`), and local LLM/ASR/TTS availability.
- `GET /api/models`, `GET /api/languages` — Model capability registry and honest Indian-language support levels.
- `GET/PUT /api/settings`, `DELETE /api/data` — Preferences, strict offline mode, and full local data wipe.
- `GET/POST/PATCH/DELETE /api/conversations` — Conversation history and search.
- `POST /api/chat/stream` — SSE streaming text chat with RAG & approved-memory injection.
- `GET/POST/DELETE /api/knowledge`, `GET /api/knowledge/search` — Local document RAG.
- `GET/POST/PATCH/DELETE /api/memory` — User-approved memory management.
- `GET /api/tools`, `PUT /api/tools/{name}/permission`, `POST /api/tools/execute`, `GET /api/tools/history` — Permission-gated MCP tools.
- `GET /api/lab/models`, `POST /api/lab/evaluate`, `GET /api/lab/runs`, `GET /api/lab/runs/export` — Speech Intelligence Lab.
