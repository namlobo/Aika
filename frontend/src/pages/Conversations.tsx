import { useEffect, useState } from "react";
import { Search, Trash2, MessageSquare } from "lucide-react";
import { Conversation, deleteConversation, fetchConversations } from "../api";

interface ConversationsProps {
  onOpenConversation: (id: string) => void;
}

export default function Conversations({ onOpenConversation }: ConversationsProps) {
  const [items, setItems] = useState<Conversation[]>([]);
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(true);

  async function load(q?: string) {
    setLoading(true);
    try {
      const data = await fetchConversations(q);
      setItems(data);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, []);

  async function handleDelete(id: string) {
    await deleteConversation(id);
    setItems((prev) => prev.filter((c) => c.id !== id));
  }

  return (
    <div className="flex h-full flex-col p-6">
      <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-lg font-semibold text-white">Conversations</h1>
          <p className="text-xs text-slate-400">Stored locally in SQLite on your machine.</p>
        </div>

        <div className="relative w-full max-w-xs">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-500" />
          <input
            type="text"
            value={query}
            onChange={(e) => {
              setQuery(e.target.value);
              load(e.target.value);
            }}
            placeholder="Search conversations..."
            className="w-full rounded-lg border border-slate-700 bg-slate-900 py-2 pl-9 pr-3 text-sm text-slate-100 placeholder-slate-500 focus:border-indigo-500 focus:outline-none"
          />
        </div>
      </div>

      {loading ? (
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
                onClick={() => handleDelete(conv.id)}
                aria-label={`Delete ${conv.title}`}
                className="rounded-lg p-2 text-slate-400 hover:bg-slate-800 hover:text-rose-400"
              >
                <Trash2 className="h-4 w-4" />
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
