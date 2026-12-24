import { FormEvent, useCallback, useEffect, useRef, useState } from "react";
import { Mic, MicOff, Square, Send, AlertTriangle, Plus } from "lucide-react";
import {
  fetchConversationDetail,
  fetchLanguages,
  HealthData,
  LanguageCapability,
  Message,
  SettingsData,
  SourceCitation,
} from "../api";
import { useAudioCapture } from "../hooks/useAudioCapture";
import { useVoiceSocket, VoiceTranscriptEvent } from "../hooks/useVoiceSocket";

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
  const [codeSwitchMode, setCodeSwitchMode] = useState<SettingsData["code_switch_mode"]>(
    settings?.code_switch_mode ?? "auto_preserve"
  );
  const [langCapabilities, setLangCapabilities] = useState<LanguageCapability[]>([]);
  const [streaming, setStreaming] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [warning, setWarning] = useState<string | null>(null);
  const activeVoiceAssistantIdRef = useRef<string | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    fetchLanguages().then(setLangCapabilities).catch(() => {});
  }, []);

  useEffect(() => {
    if (settings?.default_language) {
      setLanguage(settings.default_language);
    }
    if (settings?.code_switch_mode) {
      setCodeSwitchMode(settings.code_switch_mode);
    }
  }, [settings?.default_language, settings?.code_switch_mode]);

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

  const handleTranscript = useCallback(
    (ev: VoiceTranscriptEvent) => {
      if (ev.conversation_id && !activeConversationId) {
        onSelectConversation(ev.conversation_id);
      }
      if (!ev.text) {
        setWarning("Could not catch speech clearly. Please try speaking again.");
        return;
      }
      const now = new Date().toISOString();
      const assistantId = `voice-assistant-${Date.now()}`;
      activeVoiceAssistantIdRef.current = assistantId;
      setMessages((prev) => [
        ...prev,
        {
          id: `voice-user-${Date.now()}`,
          conversation_id: ev.conversation_id ?? activeConversationId ?? "",
          role: "user",
          content: ev.text,
          language: ev.language,
          uncertain: ev.uncertain,
          segments: ev.segments,
          created_at: now,
        },
        {
          id: assistantId,
          conversation_id: ev.conversation_id ?? activeConversationId ?? "",
          role: "assistant",
          content: "",
          language: ev.language,
          created_at: now,
        },
      ]);
    },
    [activeConversationId, onSelectConversation]
  );

  const handleLlmDelta = useCallback((delta: string) => {
    const targetId = activeVoiceAssistantIdRef.current;
    if (!targetId) return;
    setMessages((prev) =>
      prev.map((m) => (m.id === targetId ? { ...m, content: m.content + delta } : m))
    );
  }, []);

  const handleSources = useCallback((sources: SourceCitation[]) => {
    const targetId = activeVoiceAssistantIdRef.current;
    if (!targetId) return;
    setMessages((prev) =>
      prev.map((m) => (m.id === targetId ? { ...m, sources } : m))
    );
  }, []);

  const handleDone = useCallback((convId?: string) => {
    if (convId && !activeConversationId) {
      onSelectConversation(convId);
    }
    activeVoiceAssistantIdRef.current = null;
  }, [activeConversationId, onSelectConversation]);

  const { voiceState, startSession, sendAudioFrame, endUtterance, interrupt } = useVoiceSocket({
    onTranscript: handleTranscript,
    onLlmDelta: handleLlmDelta,
    onSources: handleSources,
    onDone: handleDone,
    onError: (msg) => setError(msg),
    onWarning: (msg) => setWarning(msg),
  });

  const { capturing, micError, startCapture, stopCapture } = useAudioCapture(sendAudioFrame);

  async function handleMicToggle() {
    setError(null);
    setWarning(null);
    if (capturing) {
      stopCapture();
      endUtterance();
      return;
    }
    await startSession({
      conversation_id: activeConversationId,
      language,
      code_switch_mode: codeSwitchMode,
    });
    await startCapture();
  }

  function handleInterrupt() {
    stopCapture();
    interrupt();
  }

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
          code_switch_mode: codeSwitchMode,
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

          if (event.type === "meta") {
            if (event.conversation_id && !activeConversationId) {
              onSelectConversation(event.conversation_id);
            }
            if (Array.isArray(event.sources) && event.sources.length > 0) {
              setMessages((prev) =>
                prev.map((m) =>
                  m.id === tempAssistantId ? { ...m, sources: event.sources } : m
                )
              );
            }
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

  const activeLangCap = langCapabilities.find((l) => l.code === language);

  return (
    <div className="flex h-full flex-col">
      <header className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 px-6 py-4">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-lg font-semibold text-white">Voice &amp; Text Assistant</h1>
            {activeLangCap && (
              <span
                title={activeLangCap.notes}
                className={`rounded-full px-2 py-0.5 text-[11px] font-medium capitalize ${
                  activeLangCap.support_level === "supported"
                    ? "bg-emerald-500/15 text-emerald-300"
                    : activeLangCap.support_level === "partial"
                    ? "bg-amber-500/15 text-amber-300"
                    : "bg-rose-500/15 text-rose-300"
                }`}
              >
                {activeLangCap.support_level}
              </span>
            )}
          </div>
          <p className="text-xs text-slate-400">
            Local-first multilingual &amp; code-switching assistant · State:{" "}
            <span className="font-medium capitalize text-indigo-300">{voiceState}</span>
            {activeLangCap ? ` · ${activeLangCap.notes}` : ""}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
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

          <select
            aria-label="Code-switch mode"
            value={codeSwitchMode}
            onChange={(e) =>
              setCodeSwitchMode(e.target.value as SettingsData["code_switch_mode"])
            }
            className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-sm text-slate-200 focus:border-indigo-500 focus:outline-none"
          >
            <option value="auto_preserve">Auto-preserve mix</option>
            <option value="prefer_regional">Prefer regional</option>
            <option value="prefer_english">Prefer English</option>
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

      {(error || micError) && (
        <div className="mx-6 mt-4 rounded-lg border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-sm text-rose-200">
          {error || micError}
        </div>
      )}

      {warning && (
        <div className="mx-6 mt-4 rounded-lg border border-amber-500/40 bg-amber-500/10 px-4 py-2.5 text-xs text-amber-200">
          {warning}
        </div>
      )}

      <div className="flex-1 space-y-4 overflow-y-auto px-6 py-6">
        {messages.length === 0 ? (
          <div className="flex h-full flex-col items-center justify-center text-center">
            <button
              type="button"
              onClick={handleMicToggle}
              className={`mb-4 flex h-20 w-20 items-center justify-center rounded-full border transition ${
                capturing
                  ? "animate-pulse border-rose-500 bg-rose-500/20 text-rose-300"
                  : "border-indigo-500/50 bg-indigo-500/15 text-indigo-300 hover:bg-indigo-500/25"
              }`}
            >
              {capturing ? <MicOff className="h-8 w-8" /> : <Mic className="h-8 w-8" />}
            </button>
            <h2 className="text-base font-medium text-slate-200">
              {capturing ? "Listening... Click to finish speaking" : "Tap the microphone to speak"}
            </h2>
            <p className="mt-1 max-w-md text-sm text-slate-400">
              Speak naturally in English, Hindi, Kannada, Konkani, or mixed speech, or type below.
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
                <div>
                  {msg.segments && msg.segments.length > 0 ? (
                    <span className="space-x-1">
                      {msg.segments.map((seg, idx) => (
                        <span
                          key={idx}
                          title={`ASR confidence: ${Math.round(seg.confidence * 100)}%`}
                          className={
                            seg.uncertain
                              ? "underline decoration-amber-300 decoration-wavy underline-offset-4"
                              : ""
                          }
                        >
                          {seg.text}
                        </span>
                      ))}
                    </span>
                  ) : (
                    msg.content || (msg.role === "assistant" ? "Thinking..." : "")
                  )}
                </div>
                {msg.uncertain && (
                  <div className="mt-1.5 text-[11px] text-amber-200/90">
                    Low ASR confidence — Aika may ask for clarification.
                  </div>
                )}
                {msg.sources && msg.sources.length > 0 && (
                  <div className="mt-2 flex flex-wrap gap-1.5 border-t border-slate-800 pt-2">
                    {msg.sources.map((src, sIdx) => (
                      <span
                        key={sIdx}
                        title={src.excerpt}
                        className="rounded bg-slate-800 px-2 py-0.5 text-[11px] text-indigo-300"
                      >
                        {src.filename} #{src.chunk_index + 1}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            </div>
          ))
        )}
        <div ref={bottomRef} />
      </div>

      <form onSubmit={handleSend} className="border-t border-slate-800 px-6 py-4">
        <div className="flex items-center gap-2.5">
          <button
            type="button"
            onClick={handleMicToggle}
            title={capturing ? "Stop listening and send" : "Start voice input"}
            className={`inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-xl border transition ${
              capturing
                ? "border-rose-500 bg-rose-500/20 text-rose-300"
                : "border-slate-700 bg-slate-900 text-slate-200 hover:bg-slate-800"
            }`}
          >
            {capturing ? <MicOff className="h-5 w-5" /> : <Mic className="h-5 w-5" />}
          </button>

          {voiceState !== "idle" && (
            <button
              type="button"
              onClick={handleInterrupt}
              title="Interrupt & cancel"
              className="inline-flex h-11 items-center gap-1.5 rounded-xl border border-rose-500/50 bg-rose-500/15 px-3 text-xs font-medium text-rose-200 hover:bg-rose-500/25"
            >
              <Square className="h-3.5 w-3.5 fill-current" />
              Stop
            </button>
          )}

          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Type or use the mic (e.g., 'Explain RAG in simple Kannada + English')..."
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
