import { useCallback, useEffect, useRef, useState } from "react";

import { SourceCitation, TranscriptSegment } from "../api";

export type VoiceState = "idle" | "listening" | "processing" | "speaking";

export interface VoiceTranscriptEvent {
  conversation_id?: string;
  text: string;
  language: string;
  confidence: number;
  uncertain: boolean;
  segments?: TranscriptSegment[];
}

interface UseVoiceSocketOptions {
  onTranscript: (ev: VoiceTranscriptEvent) => void;
  onLlmDelta: (delta: string) => void;
  onSources?: (sources: SourceCitation[]) => void;
  onDone: (conversationId?: string) => void;
  onError: (message: string) => void;
  onWarning: (message: string) => void;
}

export function useVoiceSocket({
  onTranscript,
  onLlmDelta,
  onSources,
  onDone,
  onError,
  onWarning,
}: UseVoiceSocketOptions) {
  const [voiceState, setVoiceState] = useState<VoiceState>("idle");
  const wsRef = useRef<WebSocket | null>(null);
  const playbackCtxRef = useRef<AudioContext | null>(null);
  const audioQueueRef = useRef<ArrayBuffer[]>([]);
  const playingRef = useRef(false);
  const activeSourceRef = useRef<AudioBufferSourceNode | null>(null);

  const flushPlayback = useCallback(() => {
    audioQueueRef.current = [];
    if (activeSourceRef.current) {
      try {
        activeSourceRef.current.stop();
      } catch {
        // already stopped
      }
      activeSourceRef.current = null;
    }
    playingRef.current = false;
  }, []);

  const playNextChunk = useCallback(async () => {
    if (playingRef.current || audioQueueRef.current.length === 0) {
      return;
    }
    playingRef.current = true;
    const next = audioQueueRef.current.shift()!;

    try {
      if (!playbackCtxRef.current) {
        playbackCtxRef.current = new AudioContext();
      }
      const ctx = playbackCtxRef.current;
      if (ctx.state === "suspended") {
        await ctx.resume();
      }
      const decoded = await ctx.decodeAudioData(next.slice(0));
      const source = ctx.createBufferSource();
      source.buffer = decoded;
      source.connect(ctx.destination);
      activeSourceRef.current = source;
      source.onended = () => {
        activeSourceRef.current = null;
        playingRef.current = false;
        playNextChunk();
      };
      source.start();
    } catch {
      playingRef.current = false;
      playNextChunk();
    }
  }, []);

  const ensureConnected = useCallback((): Promise<WebSocket> => {
    const existing = wsRef.current;
    if (existing && existing.readyState === WebSocket.OPEN) {
      return Promise.resolve(existing);
    }

    return new Promise((resolve, reject) => {
      const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
      const ws = new WebSocket(`${proto}//${window.location.host}/ws/voice`);
      ws.binaryType = "arraybuffer";

      ws.onopen = () => {
        wsRef.current = ws;
        resolve(ws);
      };
      ws.onerror = () => reject(new Error("Voice WebSocket connection failed"));
      ws.onclose = () => {
        wsRef.current = null;
        setVoiceState("idle");
      };
      ws.onmessage = (event) => {
        if (event.data instanceof ArrayBuffer) {
          audioQueueRef.current.push(event.data);
          playNextChunk();
          return;
        }
        const payload = JSON.parse(event.data as string);
        switch (payload.type) {
          case "state":
            setVoiceState(payload.state as VoiceState);
            break;
          case "transcript":
            onTranscript(payload as VoiceTranscriptEvent);
            break;
          case "llm_delta":
            onLlmDelta(payload.content as string);
            break;
          case "sources":
            onSources?.(payload.sources as SourceCitation[]);
            break;
          case "done":
            onDone(payload.conversation_id as string | undefined);
            break;
          case "tts_warning":
            onWarning(payload.message as string);
            break;
          case "error":
            onError(payload.message as string);
            break;
          case "interrupted":
            flushPlayback();
            break;
        }
      };
    });
  }, [flushPlayback, onDone, onError, onLlmDelta, onSources, onTranscript, onWarning, playNextChunk]);

  const startSession = useCallback(
    async (config: {
      conversation_id: string | null;
      language: string;
      code_switch_mode?: string;
    }) => {
      const ws = await ensureConnected();
      ws.send(JSON.stringify({ type: "start", ...config }));
    },
    [ensureConnected]
  );

  const sendAudioFrame = useCallback((pcm16: ArrayBuffer) => {
    const ws = wsRef.current;
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(pcm16);
    }
  }, []);

  const endUtterance = useCallback(() => {
    const ws = wsRef.current;
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify({ type: "end_utterance" }));
    }
  }, []);

  const interrupt = useCallback(() => {
    flushPlayback();
    const ws = wsRef.current;
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify({ type: "interrupt" }));
    }
    setVoiceState("idle");
  }, [flushPlayback]);

  useEffect(() => {
    return () => {
      flushPlayback();
      wsRef.current?.close();
    };
  }, [flushPlayback]);

  return {
    voiceState,
    startSession,
    sendAudioFrame,
    endUtterance,
    interrupt,
  };
}
