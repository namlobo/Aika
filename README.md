# Aika

**Aika** is an Indian-language-first, local-first voice AI assistant and speech intelligence platform designed around Indian languages, regional dialects, and naturally mixed-language (code-switched) conversations.

- [Product Requirements Document](docs/PRD.md)
- [Technical Architecture](docs/ARCHITECTURE.md)
- [Privacy, Security & Offline Verification](docs/PRIVACY_OFFLINE.md)

## Quick Start (Windows PowerShell)

1. Run setup to create the Python virtual environment and install dependencies:
   ```powershell
   .\scripts\setup.ps1
   ```
2. Start the backend:
   ```powershell
   .\backend\.venv\Scripts\uvicorn.exe app.main:app --app-dir backend --reload --port 8000
   ```
3. Start the frontend (in a separate terminal):
   ```powershell
   cd frontend
   npm run dev
   ```

## Optional Local AI Runtimes

Aika runs all inference locally with zero paid API keys (CPU-friendly defaults with automatic CUDA detection if available):
- **LLM:** Install [Ollama](https://ollama.com/) and pull a multilingual model: `ollama pull qwen2.5:3b`
- **Voice (ASR + TTS):** `.\backend\.venv\Scripts\pip.exe install -e "backend[voice]"`
- **RAG (Multilingual Embeddings + PDF):** `.\backend\.venv\Scripts\pip.exe install -e "backend[rag]"`

## Verification & Tests

```powershell
# Backend full test suite (API, WebSocket voice, language awareness, RAG, Memory/MCP, Speech Lab, offline isolation)
.\backend\.venv\Scripts\pytest.exe backend\tests -v

# Strict offline network-isolation check
.\backend\.venv\Scripts\python.exe .\scripts\verify_offline.py

# Frontend typecheck & production build
cd frontend; npm run build
```
