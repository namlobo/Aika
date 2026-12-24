import { FormEvent, useEffect, useRef, useState } from "react";
import { Mic, Send, AlertTriangle, Plus } from "lucide-react";
import {
  fetchConversationDetail,
  HealthData,
  Message,
  SettingsData,
} from "../api";

interface VoiceHomeProps {
  activeConversationId: string | null;
  onSelectConversation: (id: string | null) => void;
  settings: SettingsData | null;
  health: HealthData | null;
}

const LANGUAGES = [
  { code: "en-IN", label: "English (India)" },
  { code: "hi-IN", label: "Hindi + English" },
  { code: "kn-IN", label: "Kannada + English" },
  { code: "kok-IN", label: "Konkani + English" },
  { code: "ta-IN", label: "Tamil + English" },
  { code: "te-IN", label: "Telugu + English" },
  { code: "mr-IN", label: "Marathi + English" },
  { code: "bn-IN", label: "Bengali + English" },
];

export default function VoiceHome({
  activeConversationId,
  onSelectConversation,
  settings,
  health,
}: VoiceHomeProps) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [language, setLanguage] = useState(settings?.default_language ?? "en-IN");
  const [streaming, setStreaming] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (settings?.default_language) {
      setLanguage(settings.default_language);
    }
  }, [settings?.default_language]);

  useEffect(() => {
    if (!activeConversationId) {
      setMessages([]);
      return;
    }
    fetchConversationDetail(activeConversationId)
      .then((detail) => setMessages(detail.messages))
      .catch((err) => setError(err.message));
  }, [activeConversationId]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  async function handleSend(e: FormEvent) {
    e.preventDefault();
    const trimmed = input.trim();
    if (!trimmed || streaming) return;

    setError(null);
    setInput("");
    setStreaming(true);

    const tempUserId = `user-${Date.now()}`;
    const tempAssistantId = `assistant-${Date.now()}`;
    const now = new Date().toISOString();

    setMessages((prev) => [
      ...prev,
      {
        id: tempUserId,
        conversation_id: activeConversationId ?? "",
        role: "user",
        content: trimmed,
        language,
        created_at: now,
      },
      {
        id: tempAssistantId,
        conversation_id: activeConversationId ?? "",
        role: "assistant",
        content: "",
        language,
        created_at: now,
      },
    ]);

    try {
      const res = await fetch("/api/chat/stream", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          conversation_id: activeConversationId,
          message: trimmed,
          language,
        }),
      });

      if (!res.ok || !res.body) {
        throw new Error(`Request failed (${res.status})`);
      }

      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });

        const lines = buffer.split("\n\n");
        buffer = lines.pop() ?? "";

        for (const block of lines) {
          const dataLine = block.split("\n").find((l) => l.startsWith("data: "));
          if (!dataLine) continue;
          const event = JSON.parse(dataLine.slice(6));

          if (event.type === "meta" && event.conversation_id && !activeConversationId) {
            onSelectConversation(event.conversation_id);
          } else if (event.type === "delta") {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === tempAssistantId ? { ...m, content: m.content + event.content } : m
              )
            );
          } else if (event.type === "error") {
            setError(event.message);
          }
        }
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to send message");
    } finally {
      setStreaming(false);
    }
  }

  return (
    <div className="flex h-full flex-col">
      <header className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 px-6 py-4">
        <div>
          <h1 className="text-lg font-semibold text-white">Voice &amp; Text Assistant</h1>
          <p className="text-xs text-slate-400">
            Local-first multilingual &amp; code-switching assistant (Phase 1: Text foundation)
          </p>
        </div>

        <div className="flex items-center gap-3">
          <select
            aria-label="Language"
            value={language}
            onChange={(e) => setLanguage(e.target.value)}
            className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-sm text-slate-200 focus:border-indigo-500 focus:outline-none"
          >
            {LANGUAGES.map((lang) => (
              <option key={lang.code} value={lang.code}>
                {lang.label}
              </option>
            ))}
          </select>

          <button
            type="button"
            onClick={() => onSelectConversation(null)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-sm text-slate-200 hover:bg-slate-800"
          >
            <Plus className="h-4 w-4" />
            New Chat
          </button>
        </div>
      </header>

      {health && !health.llm.available && (
        <div className="mx-6 mt-4 flex items-start gap-2.5 rounded-lg border border-amber-500/40 bg-amber-500/10 px-4 py-3 text-sm text-amber-200">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-400" />
          <div>
            <span className="font-medium">Local LLM runtime not detected.</span> Start Ollama locally
            and pull a model (e.g., <code className="rounded bg-slate-900 px-1.5 py-0.5">ollama pull qwen2.5:3b</code>).
            Aika never falls back to external cloud APIs.
          </div>
        </div>
      )}

      {error && (
        <div className="mx-6 mt-4 rounded-lg border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-sm text-rose-200">
          {error}
        </div>
      )}

      <div className="flex-1 space-y-4 overflow-y-auto px-6 py-6">
        {messages.length === 0 ? (
          <div className="flex h-full flex-col items-center justify-center text-center">
            <button
              type="button"
              disabled
              title="Live microphone & VAD/ASR/TTS arrive in Phase 2"
              className="mb-4 flex h-20 w-20 cursor-not-allowed items-center justify-center rounded-full border border-indigo-500/40 bg-indigo-500/15 text-indigo-300"
            >
              <Mic className="h-8 w-8" />
            </button>
            <h2 className="text-base font-medium text-slate-200">Start a conversation with Aika</h2>
            <p className="mt-1 max-w-md text-sm text-slate-400">
              Type below in English, Hindi, Kannada, Konkani, or mixed speech. Live microphone voice
              capture &amp; spoken replies will be wired in Phase 2.
            </p>
          </div>
        ) : (
          messages.map((msg) => (
            <div
              key={msg.id}
              className={`flex ${msg.role === "user" ? "justify-end" : "justify-start"}`}
            >
              <div
                className={`max-w-2xl rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                  msg.role === "user"
                    ? "bg-indigo-600 text-white"
                    : "border border-slate-800 bg-slate-900 text-slate-200"
                }`}
              >
                {msg.content || (streaming && msg.role === "assistant" ? "Thinking..." : "")}
              </div>
            </div>
          ))
        )}
        <div ref={bottomRef} />
      </div>

      <form onSubmit={handleSend} className="border-t border-slate-800 px-6 py-4">
        <div className="flex items-center gap-3">
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask Aika anything (e.g., 'Explain RAG in simple Kannada + English')..."
            className="flex-1 rounded-xl border border-slate-700 bg-slate-900 px-4 py-3 text-sm text-slate-100 placeholder-slate-500 focus:border-indigo-500 focus:outline-none"
          />
          <button
            type="submit"
            disabled={streaming || !input.trim()}
            className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-3 text-sm font-medium text-white hover:bg-indigo-500 disabled:cursor-not-allowed disabled:opacity-50"
          >
            <Send className="h-4 w-4" />
            Send
          </button>
        </div>
      </form>
    </div>
  );
}
