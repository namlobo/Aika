import { ChangeEvent, FormEvent, useEffect, useState } from "react";
import { BookOpen, Search, Trash2, Upload } from "lucide-react";
import {
  deleteDocument,
  fetchDocuments,
  IndexedDocument,
  KnowledgeSearchHit,
  searchKnowledge,
  uploadDocument,
} from "../api";

export default function Knowledge() {
  const [docs, setDocs] = useState<IndexedDocument[]>([]);
  const [query, setQuery] = useState("");
  const [hits, setHits] = useState<KnowledgeSearchHit[]>([]);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function loadDocs() {
    try {
      setDocs(await fetchDocuments());
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load documents");
    }
  }

  useEffect(() => {
    loadDocs();
  }, []);

  async function handleFileChange(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    setError(null);
    setUploading(true);
    try {
      const created = await uploadDocument(file);
      setDocs((prev) => [created, ...prev]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed");
    } finally {
      setUploading(false);
      e.target.value = "";
    }
  }

  async function handleSearch(e: FormEvent) {
    e.preventDefault();
    const trimmed = query.trim();
    if (!trimmed) {
      setHits([]);
      return;
    }
    setError(null);
    try {
      setHits(await searchKnowledge(trimmed));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Search failed");
    }
  }

  async function handleDelete(id: string) {
    await deleteDocument(id);
    setDocs((prev) => prev.filter((d) => d.id !== id));
    setHits((prev) => prev.filter((h) => h.document_id !== id));
  }

  return (
    <div className="flex h-full flex-col space-y-6 overflow-y-auto p-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-lg font-semibold text-white">Personal Knowledge (Local RAG)</h1>
          <p className="text-xs text-slate-400">
            Import .txt, .md, or .pdf files locally for voice and text Q&amp;A.
          </p>
        </div>

        <label className="inline-flex cursor-pointer items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-500">
          <Upload className="h-4 w-4" />
          {uploading ? "Indexing..." : "Import Document"}
          <input
            type="file"
            accept=".txt,.md,.markdown,.pdf"
            onChange={handleFileChange}
            disabled={uploading}
            className="hidden"
          />
        </label>
      </div>

      {error && (
        <div className="rounded-lg border border-rose-500/40 bg-rose-500/10 px-4 py-2.5 text-sm text-rose-200">
          {error}
        </div>
      )}

      <form onSubmit={handleSearch} className="flex gap-2">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-500" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search your local knowledge base..."
            className="w-full rounded-lg border border-slate-700 bg-slate-900 py-2 pl-9 pr-3 text-sm text-slate-100 placeholder-slate-500 focus:border-indigo-500 focus:outline-none"
          />
        </div>
        <button
          type="submit"
          className="rounded-lg border border-slate-700 bg-slate-900 px-4 py-2 text-sm text-slate-200 hover:bg-slate-800"
        >
          Search
        </button>
      </form>

      {hits.length > 0 && (
        <section className="space-y-2">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
            Matching Passages
          </h2>
          {hits.map((hit, idx) => (
            <div
              key={`${hit.document_id}-${hit.chunk_index}-${idx}`}
              className="rounded-lg border border-indigo-500/30 bg-indigo-500/5 p-3 text-xs"
            >
              <div className="mb-1 flex items-center justify-between text-indigo-300">
                <span className="font-medium">
                  {hit.filename} (chunk #{hit.chunk_index + 1})
                </span>
                <span>Score: {hit.score.toFixed(2)}</span>
              </div>
              <p className="text-slate-300">{hit.content}</p>
            </div>
          ))}
        </section>
      )}

      <section className="space-y-2">
        <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
          Indexed Documents ({docs.length})
        </h2>
        {docs.length === 0 ? (
          <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-8 text-center text-sm text-slate-400">
            No documents indexed yet. Import a .txt, .md, or .pdf file to get started.
          </div>
        ) : (
          docs.map((doc) => (
            <div
              key={doc.id}
              className="flex items-center justify-between rounded-xl border border-slate-800 bg-slate-900 px-4 py-3"
            >
              <div className="flex items-center gap-3">
                <BookOpen className="h-4 w-4 text-indigo-400" />
                <div>
                  <div className="text-sm font-medium text-slate-100">{doc.filename}</div>
                  <div className="text-xs text-slate-400">
                    {doc.chunk_count} chunks · {doc.status} ·{" "}
                    {new Date(doc.created_at).toLocaleString()}
                  </div>
                </div>
              </div>
              <button
                type="button"
                onClick={() => handleDelete(doc.id)}
                aria-label={`Delete ${doc.filename}`}
                className="rounded-lg p-2 text-slate-400 hover:bg-slate-800 hover:text-rose-400"
              >
                <Trash2 className="h-4 w-4" />
              </button>
            </div>
          ))
        )}
      </section>
    </div>
  );
}
