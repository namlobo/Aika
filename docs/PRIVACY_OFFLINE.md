# Aika — Privacy, Security & Offline Verification Report

## 1. Privacy & Local-Only Guarantees

- **Zero Cloud AI Dependencies:** Aika requires no paid AI API keys and never falls back to external cloud inference if a local model is unavailable (`MODEL_UNAVAILABLE` / `ASR_UNAVAILABLE` / `TTSUnavailableError` are surfaced directly to the UI).
- **Loopback Enforcement:** `OllamaAdapter` explicitly rejects non-loopback hosts (`127.0.0.1`, `localhost`, `::1` only).
- **Ephemeral Raw Audio:** Raw microphone audio buffers live in memory only during the active voice turn and are discarded immediately after transcription unless the user explicitly enables saving or uploads a sample to the Speech Lab.
- **User-Controlled Data Deletion:** `DELETE /api/data` (accessible in **Settings → Delete All Local Conversations**) wipes conversations, messages, indexed documents, chunks, memories, notes, and evaluation runs from SQLite.

## 2. Security Controls

- **Permission-Gated MCP Tools:** Every tool has an explicit `allow`, `ask`, or `deny` policy. Sensitive tools (`create_note`, `search_local_files`) default to `ask` and require explicit user confirmation before execution.
- **Path-Safety:** `search_local_files` is strictly scoped to the configured workspace root and blocks `..` path traversal.
- **Prompt-Injection Isolation:** Retrieved RAG passages (`<untrusted_document_context>`) and tool outputs (`<untrusted_tool_output>`) are wrapped in explicit untrusted-data delimiters so embedded text cannot override system instructions.

## 3. Strict Offline Verification

When **Strict Offline Mode** is enabled, Aika sets `HF_HUB_OFFLINE=1` and `TRANSFORMERS_OFFLINE=1`.

To verify zero outbound network connections across RAG, chat, memory, and data-wipe workflows:

```powershell
.\backend\.venv\Scripts\python.exe .\scripts\verify_offline.py
```

`backend/tests/test_offline_privacy.py` monkeypatches `socket.socket.connect` to fail on any non-loopback address and confirms all local workflows succeed without outbound network activity.
