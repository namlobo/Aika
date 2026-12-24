import { FormEvent, useEffect, useState } from "react";
import { Search, Trash2, MessageSquare, Brain, Check, Plus } from "lucide-react";
import {
  Conversation,
  createMemory,
  deleteConversation,
  deleteMemory,
  fetchConversations,
  fetchMemories,
  MemoryItem,
  updateMemory,
} from "../api";

interface ConversationsProps {
  onOpenConversation: (id: string) => void;
}

export default function Conversations({ onOpenConversation }: ConversationsProps) {
  const [subTab, setSubTab] = useState<"sessions" | "memories">("sessions");
  const [items, setItems] = useState<Conversation[]>([]);
  const [memories, setMemories] = useState<MemoryItem[]>([]);
  const [query, setQuery] = useState("");
  const [newMemory, setNewMemory] = useState("");
  const [loading, setLoading] = useState(true);

  async function loadSessions(q?: string) {
    setLoading(true);
    try {
      setItems(await fetchConversations(q));
    } finally {
      setLoading(false);
    }
  }

  async function loadMemories() {
    setMemories(await fetchMemories());
  }

  useEffect(() => {
    loadSessions();
    loadMemories().catch(() => {});
  }, []);

  async function handleDeleteSession(id: string) {
    await deleteConversation(id);
    setItems((prev) => prev.filter((c) => c.id !== id));
  }

  async function handleAddMemory(e: FormEvent) {
    e.preventDefault();
    const trimmed = newMemory.trim();
    if (!trimmed) return;
    const created = await createMemory(trimmed, "fact", true);
    setMemories((prev) => [created, ...prev]);
    setNewMemory("");
  }

  async function handleToggleApprove(mem: MemoryItem) {
    const updated = await updateMemory(mem.id, { approved: !mem.approved });
    setMemories((prev) => prev.map((m) => (m.id === mem.id ? updated : m)));
  }

  async function handleDeleteMemory(id: string) {
    await deleteMemory(id);
    setMemories((prev) => prev.filter((m) => m.id !== id));
  }

  return (
    <div className="flex h-full flex-col p-6">
      <div className="mb-5 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setSubTab("sessions")}
            className={`rounded-lg px-3.5 py-1.5 text-sm font-medium ${
              subTab === "sessions"
                ? "bg-indigo-600 text-white"
                : "bg-slate-900 text-slate-300 hover:bg-slate-800"
            }`}
          >
            Past Sessions ({items.length})
          </button>
          <button
            type="button"
            onClick={() => setSubTab("memories")}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-1.5 text-sm font-medium ${
              subTab === "memories"
                ? "bg-indigo-600 text-white"
                : "bg-slate-900 text-slate-300 hover:bg-slate-800"
            }`}
          >
            <Brain className="h-4 w-4" />
            Saved Memories ({memories.length})
          </button>
        </div>

        {subTab === "sessions" && (
          <div className="relative w-full max-w-xs">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-500" />
            <input
              type="text"
              value={query}
              onChange={(e) => {
                setQuery(e.target.value);
                loadSessions(e.target.value);
              }}
              placeholder="Search conversations..."
              className="w-full rounded-lg border border-slate-700 bg-slate-900 py-2 pl-9 pr-3 text-sm text-slate-100 placeholder-slate-500 focus:border-indigo-500 focus:outline-none"
            />
          </div>
        )}
      </div>

      {subTab === "sessions" ? (
        loading ? (
          <p className="text-sm text-slate-400">Loading conversations...</p>
        ) : items.length === 0 ? (
          <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-8 text-center text-sm text-slate-400">
            No local conversations found.
          </div>
        ) : (
          <div className="space-y-2 overflow-y-auto">
            {items.map((conv) => (
              <div
                key={conv.id}
                className="flex items-center justify-between rounded-xl border border-slate-800 bg-slate-900 px-4 py-3 hover:border-slate-700"
              >
                <button
                  type="button"
                  onClick={() => onOpenConversation(conv.id)}
                  className="flex flex-1 items-center gap-3 text-left"
                >
                  <MessageSquare className="h-4 w-4 shrink-0 text-indigo-400" />
                  <div>
                    <div className="text-sm font-medium text-slate-100">{conv.title}</div>
                    <div className="text-xs text-slate-400">
                      {conv.language} · Updated {new Date(conv.updated_at).toLocaleString()}
                    </div>
                  </div>
                </button>
                <button
                  type="button"
                  onClick={() => handleDeleteSession(conv.id)}
                  aria-label={`Delete ${conv.title}`}
                  className="rounded-lg p-2 text-slate-400 hover:bg-slate-800 hover:text-rose-400"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>
            ))}
          </div>
        )
      ) : (
        <div className="flex flex-1 flex-col space-y-4 overflow-y-auto">
          <form onSubmit={handleAddMemory} className="flex gap-2">
            <input
              type="text"
              value={newMemory}
              onChange={(e) => setNewMemory(e.target.value)}
              placeholder="Add a user-approved memory (e.g., 'Explain concepts in simple Kannada + English')..."
              className="flex-1 rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-slate-100 placeholder-slate-500 focus:border-indigo-500 focus:outline-none"
            />
            <button
              type="submit"
              className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-500"
            >
              <Plus className="h-4 w-4" />
              Save Memory
            </button>
          </form>

          {memories.length === 0 ? (
            <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-8 text-center text-sm text-slate-400">
              No saved memories yet. Aika only remembers what you explicitly approve.
            </div>
          ) : (
            <div className="space-y-2">
              {memories.map((mem) => (
                <div
                  key={mem.id}
                  className="flex items-center justify-between gap-3 rounded-xl border border-slate-800 bg-slate-900 px-4 py-3"
                >
                  <div className="flex-1">
                    <div className="text-sm text-slate-100">{mem.content}</div>
                    <div className="mt-1 text-xs text-slate-400">
                      {mem.category} · {mem.approved ? "Approved (active)" : "Pending"}
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => handleToggleApprove(mem)}
                    className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-1 text-xs font-medium ${
                      mem.approved
                        ? "bg-emerald-500/15 text-emerald-300"
                        : "bg-slate-800 text-slate-300"
                    }`}
                  >
                    <Check className="h-3.5 w-3.5" />
                    {mem.approved ? "Approved" : "Approve"}
                  </button>
                  <button
                    type="button"
                    onClick={() => handleDeleteMemory(mem.id)}
                    aria-label="Delete memory"
                    className="rounded-lg p-2 text-slate-400 hover:bg-slate-800 hover:text-rose-400"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
