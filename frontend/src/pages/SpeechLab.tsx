import { ChangeEvent, FormEvent, useEffect, useState } from "react";
import { Download, FlaskConical, Play, Trash2, Upload } from "lucide-react";
import {
  deleteEvalRun,
  EvalRun,
  evaluateLabAudio,
  fetchEvalRuns,
  fetchLabModels,
  LabModel,
} from "../api";

const ERROR_CATEGORIES = [
  "code_switching",
  "accent",
  "noise",
  "named_entities",
  "regional_dialect",
];

export default function SpeechLab() {
  const [models, setModels] = useState<LabModel[]>([]);
  const [selectedModels, setSelectedModels] = useState<string[]>([]);
  const [file, setFile] = useState<File | null>(null);
  const [reference, setReference] = useState("");
  const [language, setLanguage] = useState("hi-IN");
  const [tags, setTags] = useState<string[]>(["code_switching"]);
  const [running, setRunning] = useState(false);
  const [latestRun, setLatestRun] = useState<EvalRun | null>(null);
  const [runs, setRuns] = useState<EvalRun[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchLabModels()
      .then((list) => {
        setModels(list);
        setSelectedModels(list.slice(0, 2).map((m) => m.id));
      })
      .catch(() => {});
    fetchEvalRuns().then(setRuns).catch(() => {});
  }, []);

  function toggleModel(id: string) {
    setSelectedModels((prev) =>
      prev.includes(id) ? prev.filter((m) => m !== id) : [...prev, id]
    );
  }

  function toggleTag(tag: string) {
    setTags((prev) =>
      prev.includes(tag) ? prev.filter((t) => t !== tag) : [...prev, tag]
    );
  }

  function handleFile(e: ChangeEvent<HTMLInputElement>) {
    const f = e.target.files?.[0] ?? null;
    setFile(f);
  }

  async function handleEvaluate(e: FormEvent) {
    e.preventDefault();
    if (!file) {
      setError("Please select a 16-bit PCM .wav audio file.");
      return;
    }
    if (selectedModels.length === 0) {
      setError("Select at least one ASR model to evaluate.");
      return;
    }
    setError(null);
    setRunning(true);
    try {
      const run = await evaluateLabAudio({
        file,
        models: selectedModels,
        referenceTranscript: reference,
        language,
        errorTags: tags,
      });
      setLatestRun(run);
      setRuns((prev) => [run, ...prev]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Evaluation failed");
    } finally {
      setRunning(false);
    }
  }

  async function handleDeleteRun(id: string) {
    await deleteEvalRun(id);
    setRuns((prev) => prev.filter((r) => r.id !== id));
    if (latestRun?.id === id) setLatestRun(null);
  }

  return (
    <div className="h-full space-y-6 overflow-y-auto p-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-lg font-semibold text-white">Speech Intelligence Lab</h1>
          <p className="text-xs text-slate-400">
            Compare local ASR models side-by-side and compute WER / CER against reference transcripts.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <a
            href="/api/lab/runs/export?format=json"
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs text-slate-200 hover:bg-slate-800"
          >
            <Download className="h-3.5 w-3.5" />
            Export JSON
          </a>
          <a
            href="/api/lab/runs/export?format=csv"
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs text-slate-200 hover:bg-slate-800"
          >
            <Download className="h-3.5 w-3.5" />
            Export CSV
          </a>
        </div>
      </div>

      {error && (
        <div className="rounded-lg border border-rose-500/40 bg-rose-500/10 px-4 py-2.5 text-sm text-rose-200">
          {error}
        </div>
      )}

      <form onSubmit={handleEvaluate} className="space-y-4 rounded-xl border border-slate-800 bg-slate-900 p-5">
        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label className="mb-1.5 block text-xs text-slate-400">Test Audio (.wav, 16-bit PCM)</label>
            <label className="flex cursor-pointer items-center gap-2 rounded-lg border border-dashed border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-300 hover:border-indigo-500">
              <Upload className="h-4 w-4 text-indigo-400" />
              <span className="truncate">{file ? file.name : "Choose WAV audio file..."}</span>
              <input type="file" accept=".wav,audio/wav" onChange={handleFile} className="hidden" />
            </label>
          </div>

          <div>
            <label className="mb-1.5 block text-xs text-slate-400">Language Hint</label>
            <select
              value={language}
              onChange={(e) => setLanguage(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100"
            >
              <option value="en-IN">English (India)</option>
              <option value="hi-IN">Hindi + English</option>
              <option value="kn-IN">Kannada + English</option>
              <option value="kok-IN">Konkani + English</option>
              <option value="ta-IN">Tamil + English</option>
              <option value="te-IN">Telugu + English</option>
              <option value="mr-IN">Marathi + English</option>
            </select>
          </div>
        </div>

        <div>
          <label className="mb-1.5 block text-xs text-slate-400">
            Reference Transcript (optional — required for WER/CER)
          </label>
          <textarea
            rows={2}
            value={reference}
            onChange={(e) => setReference(e.target.value)}
            placeholder="Type the ground-truth transcript here..."
            className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100 placeholder-slate-500"
          />
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <div className="mb-1.5 text-xs text-slate-400">ASR Models to Compare</div>
            <div className="flex flex-wrap gap-2">
              {models.map((m) => (
                <label
                  key={m.id}
                  className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs text-slate-200"
                >
                  <input
                    type="checkbox"
                    checked={selectedModels.includes(m.id)}
                    onChange={() => toggleModel(m.id)}
                    className="accent-indigo-500"
                  />
                  {m.id}
                </label>
              ))}
            </div>
          </div>

          <div>
            <div className="mb-1.5 text-xs text-slate-400">Error / Condition Tags</div>
            <div className="flex flex-wrap gap-1.5">
              {ERROR_CATEGORIES.map((tag) => (
                <button
                  key={tag}
                  type="button"
                  onClick={() => toggleTag(tag)}
                  className={`rounded-full px-2.5 py-1 text-xs ${
                    tags.includes(tag)
                      ? "bg-indigo-600 text-white"
                      : "bg-slate-800 text-slate-400 hover:text-slate-200"
                  }`}
                >
                  {tag}
                </button>
              ))}
            </div>
          </div>
        </div>

        <button
          type="submit"
          disabled={running}
          className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-500 disabled:opacity-50"
        >
          <Play className="h-4 w-4" />
          {running ? "Evaluating..." : "Run Comparison"}
        </button>
      </form>

      {latestRun && (
        <section className="space-y-3">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
            Side-by-Side Comparison · {latestRun.audio_filename}
          </h2>
          <div className="grid gap-3 md:grid-cols-2">
            {latestRun.results.map((res) => (
              <div
                key={res.model_id}
                className="rounded-xl border border-slate-800 bg-slate-900 p-4 text-sm"
              >
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-indigo-300">{res.model_id}</span>
                  {res.latency_ms !== undefined && (
                    <span className="text-xs text-slate-400">{res.latency_ms} ms</span>
                  )}
                </div>

                {res.error ? (
                  <p className="mt-2 text-xs text-rose-300">{res.error}</p>
                ) : (
                  <>
                    <p className="mt-2 rounded-lg bg-slate-950 p-3 text-xs text-slate-200">
                      {res.transcript || "(empty)"}
                    </p>
                    <div className="mt-2 flex flex-wrap gap-3 text-xs text-slate-400">
                      <span>Confidence: {Math.round((res.confidence ?? 0) * 100)}%</span>
                      {res.metrics && (
                        <>
                          <span className="text-emerald-300">
                            WER: {(res.metrics.wer * 100).toFixed(1)}%
                          </span>
                          <span className="text-sky-300">
                            CER: {(res.metrics.cer * 100).toFixed(1)}%
                          </span>
                          <span>
                            S:{res.metrics.substitutions} I:{res.metrics.insertions} D:
                            {res.metrics.deletions}
                          </span>
                        </>
                      )}
                    </div>
                  </>
                )}
              </div>
            ))}
          </div>
        </section>
      )}

      <section className="space-y-2">
        <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
          Saved Evaluation Runs ({runs.length})
        </h2>
        {runs.length === 0 ? (
          <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-6 text-center text-xs text-slate-400">
            No evaluation runs yet.
          </div>
        ) : (
          runs.map((run) => (
            <div
              key={run.id}
              className="flex items-center justify-between rounded-xl border border-slate-800 bg-slate-900 px-4 py-3 text-xs"
            >
              <button
                type="button"
                onClick={() => setLatestRun(run)}
                className="flex flex-1 items-center gap-3 text-left"
              >
                <FlaskConical className="h-4 w-4 text-indigo-400" />
                <div>
                  <div className="font-medium text-slate-100">
                    {run.audio_filename} ({run.language})
                  </div>
                  <div className="text-slate-400">
                    {run.results.length} model(s) · {run.error_tags.join(", ") || "no tags"}
                  </div>
                </div>
              </button>
              <button
                type="button"
                onClick={() => handleDeleteRun(run.id)}
                className="rounded p-1.5 text-slate-400 hover:bg-slate-800 hover:text-rose-400"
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
