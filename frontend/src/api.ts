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

export interface SourceCitation {
  filename: string;
  chunk_index: number;
  score: number;
  excerpt: string;
}

export interface IndexedDocument {
  id: string;
  filename: string;
  chunk_count: number;
  status: string;
  created_at: string;
}

export interface KnowledgeSearchHit {
  document_id: string;
  filename: string;
  chunk_index: number;
  content: string;
  score: number;
}

export interface MemoryItem {
  id: string;
  content: string;
  category: string;
  approved: boolean;
  source_conversation_id?: string | null;
  created_at: string;
  updated_at: string;
}

export interface ToolInfo {
  name: string;
  server: string;
  description: string;
  sensitive: boolean;
  permission: "allow" | "ask" | "deny";
}

export interface ToolExecution {
  id: string;
  tool_name: string;
  arguments_json: string;
  status: string;
  result_preview?: string | null;
  created_at: string;
}

export interface LabModel {
  id: string;
  available: boolean;
  runtime: string;
  model?: string;
  error?: string;
}

export interface LabModelResult {
  model_id: string;
  transcript?: string;
  detected_language?: string;
  confidence?: number;
  uncertain?: boolean;
  latency_ms?: number;
  metrics?: {
    wer: number;
    cer: number;
    substitutions: number;
    insertions: number;
    deletions: number;
    ref_words: number;
    hyp_words: number;
  } | null;
  error?: string;
}

export interface EvalRun {
  id: string;
  audio_filename: string;
  language: string;
  reference_transcript: string;
  error_tags: string[];
  results: LabModelResult[];
  created_at: string;
}

export interface Message {
  id: string;
  conversation_id: string;
  role: "user" | "assistant" | "system";
  content: string;
  language?: string | null;
  uncertain?: boolean;
  segments?: TranscriptSegment[];
  sources?: SourceCitation[];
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

export async function fetchDocuments(): Promise<IndexedDocument[]> {
  const res = await fetch("/api/knowledge");
  if (!res.ok) throw new Error("Failed to load documents");
  return res.json();
}

export async function uploadDocument(file: File): Promise<IndexedDocument> {
  const form = new FormData();
  form.append("file", file);
  const res = await fetch("/api/knowledge/upload", { method: "POST", body: form });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Upload failed");
  }
  return res.json();
}

export async function searchKnowledge(q: string): Promise<KnowledgeSearchHit[]> {
  const res = await fetch(`/api/knowledge/search?q=${encodeURIComponent(q)}`);
  if (!res.ok) throw new Error("Search failed");
  return res.json();
}

export async function deleteDocument(id: string): Promise<void> {
  const res = await fetch(`/api/knowledge/${id}`, { method: "DELETE" });
  if (!res.ok) throw new Error("Failed to delete document");
}

export async function fetchMemories(): Promise<MemoryItem[]> {
  const res = await fetch("/api/memory");
  if (!res.ok) throw new Error("Failed to load memories");
  return res.json();
}

export async function createMemory(content: string, category = "fact", approved = true): Promise<MemoryItem> {
  const res = await fetch("/api/memory", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ content, category, approved }),
  });
  if (!res.ok) throw new Error("Failed to create memory");
  return res.json();
}

export async function updateMemory(
  id: string,
  patch: Partial<Pick<MemoryItem, "content" | "category" | "approved">>
): Promise<MemoryItem> {
  const res = await fetch(`/api/memory/${id}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(patch),
  });
  if (!res.ok) throw new Error("Failed to update memory");
  return res.json();
}

export async function deleteMemory(id: string): Promise<void> {
  const res = await fetch(`/api/memory/${id}`, { method: "DELETE" });
  if (!res.ok) throw new Error("Failed to delete memory");
}

export async function fetchTools(): Promise<ToolInfo[]> {
  const res = await fetch("/api/tools");
  if (!res.ok) throw new Error("Failed to load tools");
  return res.json();
}

export async function updateToolPermission(
  toolName: string,
  permission: ToolInfo["permission"]
): Promise<void> {
  const res = await fetch(`/api/tools/${toolName}/permission`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ permission }),
  });
  if (!res.ok) throw new Error("Failed to update permission");
}

export async function executeTool(
  tool_name: string,
  argumentsObj: Record<string, unknown>,
  confirmed = false
): Promise<{ status: string; output?: string; message?: string }> {
  const res = await fetch("/api/tools/execute", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ tool_name, arguments: argumentsObj, confirmed }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Tool execution failed");
  }
  return res.json();
}

export async function fetchToolHistory(): Promise<ToolExecution[]> {
  const res = await fetch("/api/tools/history");
  if (!res.ok) throw new Error("Failed to load tool history");
  return res.json();
}

export async function fetchLabModels(): Promise<LabModel[]> {
  const res = await fetch("/api/lab/models");
  if (!res.ok) throw new Error("Failed to load ASR models");
  return res.json();
}

export async function evaluateLabAudio(params: {
  file: File;
  models: string[];
  referenceTranscript: string;
  language: string;
  errorTags: string[];
}): Promise<EvalRun> {
  const form = new FormData();
  form.append("file", params.file);
  form.append("models", params.models.join(","));
  form.append("reference_transcript", params.referenceTranscript);
  form.append("language", params.language);
  form.append("error_tags", JSON.stringify(params.errorTags));
  const res = await fetch("/api/lab/evaluate", { method: "POST", body: form });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Evaluation failed");
  }
  return res.json();
}

export async function fetchEvalRuns(): Promise<EvalRun[]> {
  const res = await fetch("/api/lab/runs");
  if (!res.ok) throw new Error("Failed to load evaluation runs");
  return res.json();
}

export async function deleteEvalRun(id: string): Promise<void> {
  const res = await fetch(`/api/lab/runs/${id}`, { method: "DELETE" });
  if (!res.ok) throw new Error("Failed to delete evaluation run");
}
