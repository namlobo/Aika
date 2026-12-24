export interface ModelCapability {
  id: string;
  name: string;
  kind: "asr" | "llm" | "tts" | "embedding";
  runtime: string;
  recommended_hardware: string;
  supported_languages: string[];
  limitations: string;
}

export interface SettingsData {
  default_language: string;
  code_switch_mode: "auto_preserve" | "prefer_regional" | "prefer_english";
  default_llm_model: string;
  offline_mode: boolean;
  save_raw_audio: boolean;
}

export interface HealthData {
  status: string;
  app: string;
  offline_mode: boolean;
  python_version: string;
  llm: {
    available: boolean;
    runtime: string;
    models: string[];
    error?: string;
  };
}

export interface Conversation {
  id: string;
  title: string;
  language: string;
  created_at: string;
  updated_at: string;
}

export interface LanguageCapability {
  code: string;
  name: string;
  native_name: string;
  support_level: "supported" | "partial" | "experimental";
  asr_support: boolean;
  llm_support: boolean;
  tts_support: boolean;
  notes: string;
}

export interface TranscriptSegment {
  text: string;
  confidence: number;
  uncertain: boolean;
}

export interface Message {
  id: string;
  conversation_id: string;
  role: "user" | "assistant" | "system";
  content: string;
  language?: string | null;
  uncertain?: boolean;
  segments?: TranscriptSegment[];
  created_at: string;
}

export interface ConversationDetail extends Conversation {
  messages: Message[];
}

export async function fetchHealth(): Promise<HealthData> {
  const res = await fetch("/api/health");
  if (!res.ok) throw new Error("Failed to reach Aika backend");
  return res.json();
}

export async function fetchSettings(): Promise<SettingsData> {
  const res = await fetch("/api/settings");
  if (!res.ok) throw new Error("Failed to load settings");
  return res.json();
}

export async function updateSettings(patch: Partial<SettingsData>): Promise<SettingsData> {
  const res = await fetch("/api/settings", {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(patch),
  });
  if (!res.ok) throw new Error("Failed to save settings");
  return res.json();
}

export async function fetchModels(): Promise<ModelCapability[]> {
  const res = await fetch("/api/models");
  if (!res.ok) throw new Error("Failed to load models");
  return res.json();
}

export async function fetchLanguages(): Promise<LanguageCapability[]> {
  const res = await fetch("/api/languages");
  if (!res.ok) throw new Error("Failed to load language capabilities");
  return res.json();
}

export async function fetchConversations(q?: string): Promise<Conversation[]> {
  const url = q ? `/api/conversations?q=${encodeURIComponent(q)}` : "/api/conversations";
  const res = await fetch(url);
  if (!res.ok) throw new Error("Failed to load conversations");
  return res.json();
}

export async function fetchConversationDetail(id: string): Promise<ConversationDetail> {
  const res = await fetch(`/api/conversations/${id}`);
  if (!res.ok) throw new Error("Failed to load conversation");
  return res.json();
}

export async function deleteConversation(id: string): Promise<void> {
  const res = await fetch(`/api/conversations/${id}`, { method: "DELETE" });
  if (!res.ok) throw new Error("Failed to delete conversation");
}

export async function deleteAllData(): Promise<{ deleted_conversations: number }> {
  const res = await fetch("/api/data", { method: "DELETE" });
  if (!res.ok) throw new Error("Failed to delete local data");
  return res.json();
}
