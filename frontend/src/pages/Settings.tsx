import { useEffect, useState } from "react";
import { Shield, Trash2, Cpu } from "lucide-react";
import {
  deleteAllData,
  fetchModels,
  ModelCapability,
  SettingsData,
  updateSettings,
} from "../api";

interface SettingsProps {
  settings: SettingsData | null;
  onSettingsChange: (next: SettingsData) => void;
}

export default function Settings({ settings, onSettingsChange }: SettingsProps) {
  const [models, setModels] = useState<ModelCapability[]>([]);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  useEffect(() => {
    fetchModels().then(setModels).catch(() => {});
  }, []);

  if (!settings) {
    return <div className="p-6 text-sm text-slate-400">Loading settings...</div>;
  }

  async function save(patch: Partial<SettingsData>) {
    const updated = await updateSettings(patch);
    onSettingsChange(updated);
    setStatusMsg("Settings saved locally.");
    setTimeout(() => setStatusMsg(null), 2500);
  }

  async function handleWipeAll() {
    if (!window.confirm("Delete all local conversations and messages? This cannot be undone.")) {
      return;
    }
    const res = await deleteAllData();
    setStatusMsg(`Deleted ${res.deleted_conversations} local conversation(s).`);
  }

  return (
    <div className="h-full space-y-6 overflow-y-auto p-6">
      <div>
        <h1 className="text-lg font-semibold text-white">Settings &amp; Privacy</h1>
        <p className="text-xs text-slate-400">
          Configure local models, Indian-language preferences, and strict offline controls.
        </p>
      </div>

      {statusMsg && (
        <div className="rounded-lg border border-emerald-500/40 bg-emerald-500/10 px-4 py-2.5 text-sm text-emerald-200">
          {statusMsg}
        </div>
      )}

      <section className="space-y-4 rounded-xl border border-slate-800 bg-slate-900 p-5">
        <h2 className="text-sm font-semibold text-slate-200">Language &amp; Code-Switching</h2>
        <div className="grid gap-4 sm:grid-cols-2">
          <label className="block text-xs text-slate-400">
            Default Language
            <select
              value={settings.default_language}
              onChange={(e) => save({ default_language: e.target.value })}
              className="mt-1.5 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100"
            >
              <option value="en-IN">English (India)</option>
              <option value="hi-IN">Hindi + English</option>
              <option value="kn-IN">Kannada + English</option>
              <option value="kok-IN">Konkani + English</option>
              <option value="ta-IN">Tamil + English</option>
              <option value="te-IN">Telugu + English</option>
              <option value="mr-IN">Marathi + English</option>
              <option value="bn-IN">Bengali + English</option>
            </select>
          </label>

          <label className="block text-xs text-slate-400">
            Code-Switching Behavior
            <select
              value={settings.code_switch_mode}
              onChange={(e) =>
                save({
                  code_switch_mode: e.target.value as SettingsData["code_switch_mode"],
                })
              }
              className="mt-1.5 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100"
            >
              <option value="auto_preserve">Auto-preserve mixed language</option>
              <option value="prefer_regional">Prefer regional language</option>
              <option value="prefer_english">Prefer English</option>
            </select>
          </label>
        </div>
      </section>

      <section className="space-y-4 rounded-xl border border-slate-800 bg-slate-900 p-5">
        <div className="flex items-center gap-2">
          <Shield className="h-4 w-4 text-emerald-400" />
          <h2 className="text-sm font-semibold text-slate-200">Privacy &amp; Offline Mode</h2>
        </div>

        <label className="flex items-center justify-between gap-4 text-sm text-slate-300">
          <div>
            <div className="font-medium">Strict Offline Mode</div>
            <div className="text-xs text-slate-400">
              Sets HF_HUB_OFFLINE=1 / TRANSFORMERS_OFFLINE=1 and blocks model downloads.
            </div>
          </div>
          <input
            type="checkbox"
            checked={settings.offline_mode}
            onChange={(e) => save({ offline_mode: e.target.checked })}
            className="h-4 w-4 accent-indigo-500"
          />
        </label>

        <label className="flex items-center justify-between gap-4 text-sm text-slate-300">
          <div>
            <div className="font-medium">Save Raw Audio Recordings</div>
            <div className="text-xs text-slate-400">
              Off by default. Audio stays ephemeral in memory unless enabled.
            </div>
          </div>
          <input
            type="checkbox"
            checked={settings.save_raw_audio}
            onChange={(e) => save({ save_raw_audio: e.target.checked })}
            className="h-4 w-4 accent-indigo-500"
          />
        </label>

        <div className="pt-2">
          <button
            type="button"
            onClick={handleWipeAll}
            className="inline-flex items-center gap-2 rounded-lg border border-rose-500/40 bg-rose-500/10 px-3.5 py-2 text-xs font-medium text-rose-200 hover:bg-rose-500/20"
          >
            <Trash2 className="h-3.5 w-3.5" />
            Delete All Local Conversations
          </button>
        </div>
      </section>

      <section className="space-y-3 rounded-xl border border-slate-800 bg-slate-900 p-5">
        <div className="flex items-center gap-2">
          <Cpu className="h-4 w-4 text-indigo-400" />
          <h2 className="text-sm font-semibold text-slate-200">Local Model Capabilities &amp; Limitations</h2>
        </div>
        <div className="space-y-3">
          {models.map((m) => (
            <div key={m.id} className="rounded-lg border border-slate-800 bg-slate-950 p-3.5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-sm font-medium text-slate-100">{m.name}</span>
                <span className="rounded bg-slate-800 px-2 py-0.5 text-xs uppercase text-slate-300">
                  {m.kind} · {m.runtime}
                </span>
              </div>
              <p className="mt-1 text-xs text-slate-400">
                <strong>Languages:</strong> {m.supported_languages.join(", ")}
              </p>
              <p className="mt-1 text-xs text-amber-300/90">
                <strong>Limitations:</strong> {m.limitations}
              </p>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
