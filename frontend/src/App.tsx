import { useEffect, useState } from "react";
import {
  Mic,
  MessageSquare,
  BookOpen,
  FlaskConical,
  Wrench,
  Settings as SettingsIcon,
} from "lucide-react";
import { fetchHealth, fetchSettings, HealthData, SettingsData } from "./api";
import VoiceHome from "./pages/VoiceHome";
import Conversations from "./pages/Conversations";
import Settings from "./pages/Settings";

type NavKey = "home" | "conversations" | "knowledge" | "lab" | "tools" | "settings";

const NAV_ITEMS: { key: NavKey; label: string; icon: typeof Mic }[] = [
  { key: "home", label: "Voice Assistant", icon: Mic },
  { key: "conversations", label: "Conversations", icon: MessageSquare },
  { key: "knowledge", label: "Knowledge", icon: BookOpen },
  { key: "lab", label: "Speech Lab", icon: FlaskConical },
  { key: "tools", label: "Tools & MCP", icon: Wrench },
  { key: "settings", label: "Settings", icon: SettingsIcon },
];

function PlaceholderPage({ title, phase }: { title: string; phase: string }) {
  return (
    <div className="flex h-full flex-col items-center justify-center p-8 text-center">
      <h1 className="text-lg font-semibold text-white">{title}</h1>
      <p className="mt-2 max-w-md text-sm text-slate-400">
        Scheduled for {phase}. The navigation shell is ready and will be wired in that phase.
      </p>
    </div>
  );
}

export default function App() {
  const [tab, setTab] = useState<NavKey>("home");
  const [activeConversationId, setActiveConversationId] = useState<string | null>(null);
  const [settings, setSettings] = useState<SettingsData | null>(null);
  const [health, setHealth] = useState<HealthData | null>(null);

  useEffect(() => {
    fetchSettings().then(setSettings).catch(() => {});
    fetchHealth().then(setHealth).catch(() => {});
  }, []);

  return (
    <div className="flex h-screen bg-slate-950 text-slate-100">
      <aside className="flex w-60 shrink-0 flex-col border-r border-slate-800 bg-slate-900/60 p-4">
        <div className="mb-6 px-2">
          <div className="text-xl font-bold tracking-tight text-white">Aika</div>
          <div className="text-xs text-slate-400">Indian-Language Voice AI</div>
        </div>

        <nav className="flex-1 space-y-1">
          {NAV_ITEMS.map(({ key, label, icon: Icon }) => (
            <button
              key={key}
              type="button"
              onClick={() => setTab(key)}
              className={`flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition ${
                tab === key
                  ? "bg-indigo-600 text-white"
                  : "text-slate-300 hover:bg-slate-800 hover:text-white"
              }`}
            >
              <Icon className="h-4 w-4" />
              {label}
            </button>
          ))}
        </nav>

        <div className="mt-4 rounded-lg border border-slate-800 bg-slate-950/70 px-3 py-2 text-xs text-slate-400">
          <div className="flex items-center justify-between">
            <span>Backend</span>
            <span className={health ? "text-emerald-400" : "text-amber-400"}>
              {health ? "Connected" : "Checking..."}
            </span>
          </div>
          <div className="mt-1 flex items-center justify-between">
            <span>Mode</span>
            <span>{settings?.offline_mode ? "Strict Offline" : "Local"}</span>
          </div>
        </div>
      </aside>

      <main className="flex-1 overflow-hidden">
        {tab === "home" && (
          <VoiceHome
            activeConversationId={activeConversationId}
            onSelectConversation={setActiveConversationId}
            settings={settings}
            health={health}
          />
        )}
        {tab === "conversations" && (
          <Conversations
            onOpenConversation={(id) => {
              setActiveConversationId(id);
              setTab("home");
            }}
          />
        )}
        {tab === "knowledge" && <PlaceholderPage title="Personal Knowledge (RAG)" phase="Phase 4" />}
        {tab === "lab" && <PlaceholderPage title="Speech Intelligence Lab" phase="Phase 6" />}
        {tab === "tools" && <PlaceholderPage title="Tools & MCP Integrations" phase="Phase 5" />}
        {tab === "settings" && <Settings settings={settings} onSettingsChange={setSettings} />}
      </main>
    </div>
  );
}
