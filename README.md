# Aika

**Aika** is a voice-first, local-first AI assistant and speech intelligence platform designed around Indian languages, regional dialects, and naturally mixed-language (code-switched) conversations.

See [docs/PRD.md](docs/PRD.md) for the full Product Requirements Document.

## Quick Start (Windows PowerShell)

1. Run the setup script to create the Python virtual environment and install dependencies:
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

## Local Model Runtime

Aika runs all inference locally with no paid API keys:
- **LLM:** [Ollama](https://ollama.com/) (recommended, e.g., `ollama pull qwen2.5:3b`) or embedded `llama-cpp-python` GGUF models.
- **Hardware:** Defaults to CPU-friendly quantized profiles when no NVIDIA GPU is detected, with optional CUDA acceleration.
