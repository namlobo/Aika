import { useEffect, useState } from "react";
import { Play, ShieldAlert, Wrench } from "lucide-react";
import {
  executeTool,
  fetchToolHistory,
  fetchTools,
  ToolExecution,
  ToolInfo,
  updateToolPermission,
} from "../api";

export default function Tools() {
  const [tools, setTools] = useState<ToolInfo[]>([]);
  const [history, setHistory] = useState<ToolExecution[]>([]);
  const [selectedTool, setSelectedTool] = useState<string>("list_notes");
  const [argsText, setArgsText] = useState<string>("{}");
  const [output, setOutput] = useState<string | null>(null);
  const [pendingConfirm, setPendingConfirm] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function loadAll() {
    const [t, h] = await Promise.all([fetchTools(), fetchToolHistory()]);
    setTools(t);
    setHistory(h);
  }

  useEffect(() => {
    loadAll().catch(() => {});
  }, []);

  async function handlePermissionChange(toolName: string, permission: ToolInfo["permission"]) {
    await updateToolPermission(toolName, permission);
    setTools((prev) =>
      prev.map((t) => (t.name === toolName ? { ...t, permission } : t))
    );
  }

  async function runSelected(confirmed = false) {
    setError(null);
    setOutput(null);
    setPendingConfirm(null);
    try {
      const parsed = JSON.parse(argsText || "{}");
      const res = await executeTool(selectedTool, parsed, confirmed);
      if (res.status === "confirmation_required") {
        setPendingConfirm(res.message || "Confirm tool execution?");
        return;
      }
      setOutput(res.output ?? "");
      setHistory(await fetchToolHistory());
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to run tool");
    }
  }

  return (
    <div className="h-full space-y-6 overflow-y-auto p-6">
      <div>
        <h1 className="text-lg font-semibold text-white">Tools &amp; MCP Integrations</h1>
        <p className="text-xs text-slate-400">
          Permission-gated local MCP tools with explicit confirmation and execution audit logs.
        </p>
      </div>

      <section className="space-y-3">
        <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
          Registered Local MCP Tools
        </h2>
        <div className="grid gap-3 md:grid-cols-2">
          {tools.map((tool) => (
            <div
              key={tool.name}
              className="flex flex-col justify-between rounded-xl border border-slate-800 bg-slate-900 p-4"
            >
              <div>
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <Wrench className="h-4 w-4 text-indigo-400" />
                    <span className="text-sm font-medium text-slate-100">{tool.name}</span>
                  </div>
                  <span
                    className={`rounded px-2 py-0.5 text-[11px] font-medium ${
                      tool.sensitive
                        ? "bg-amber-500/15 text-amber-300"
                        : "bg-emerald-500/15 text-emerald-300"
                    }`}
                  >
                    {tool.sensitive ? "Sensitive" : "Safe"} · {tool.server}
                  </span>
                </div>
                <p className="mt-1.5 text-xs text-slate-400">{tool.description}</p>
              </div>

              <div className="mt-3 flex items-center justify-between border-t border-slate-800 pt-3 text-xs">
                <span className="text-slate-400">Permission</span>
                <select
                  value={tool.permission}
                  onChange={(e) =>
                    handlePermissionChange(tool.name, e.target.value as ToolInfo["permission"])
                  }
                  className="rounded border border-slate-700 bg-slate-950 px-2.5 py-1 text-slate-200"
                >
                  <option value="allow">Allow</option>
                  <option value="ask">Ask</option>
                  <option value="deny">Deny</option>
                </select>
              </div>
            </div>
          ))}
        </div>
      </section>

      <section className="space-y-3 rounded-xl border border-slate-800 bg-slate-900 p-4">
        <h2 className="text-sm font-semibold text-slate-200">Test Tool Execution</h2>
        <div className="grid gap-3 sm:grid-cols-3">
          <select
            value={selectedTool}
            onChange={(e) => setSelectedTool(e.target.value)}
            className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100"
          >
            {tools.map((t) => (
              <option key={t.name} value={t.name}>
                {t.name}
              </option>
            ))}
          </select>
          <input
            type="text"
            value={argsText}
            onChange={(e) => setArgsText(e.target.value)}
            placeholder='Arguments JSON (e.g. {"query": "notes"})'
            className="sm:col-span-2 rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 font-mono text-xs text-slate-100"
          />
        </div>
        <button
          type="button"
          onClick={() => runSelected(false)}
          className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-2 text-xs font-medium text-white hover:bg-indigo-500"
        >
          <Play className="h-3.5 w-3.5" />
          Run Tool
        </button>

        {pendingConfirm && (
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-amber-500/40 bg-amber-500/10 p-3 text-xs text-amber-200">
            <div className="flex items-center gap-2">
              <ShieldAlert className="h-4 w-4 text-amber-400" />
              <span>{pendingConfirm}</span>
            </div>
            <button
              type="button"
              onClick={() => runSelected(true)}
              className="rounded bg-amber-500 px-3 py-1 font-medium text-slate-950 hover:bg-amber-400"
            >
              Confirm &amp; Execute
            </button>
          </div>
        )}

        {error && (
          <div className="rounded-lg border border-rose-500/40 bg-rose-500/10 p-3 text-xs text-rose-200">
            {error}
          </div>
        )}

        {output !== null && (
          <pre className="max-h-48 overflow-auto rounded-lg border border-slate-800 bg-slate-950 p-3 text-xs text-emerald-300">
            {output}
          </pre>
        )}
      </section>

      <section className="space-y-2">
        <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
          Execution Audit History ({history.length})
        </h2>
        {history.length === 0 ? (
          <p className="text-xs text-slate-500">No tool executions recorded yet.</p>
        ) : (
          <div className="space-y-1.5">
            {history.map((item) => (
              <div
                key={item.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-800 bg-slate-900 px-3.5 py-2 text-xs"
              >
                <div>
                  <span className="font-medium text-slate-200">{item.tool_name}</span>{" "}
                  <span className="text-slate-400">{item.arguments_json}</span>
                </div>
                <div className="flex items-center gap-3">
                  <span
                    className={
                      item.status === "executed" ? "text-emerald-400" : "text-rose-400"
                    }
                  >
                    {item.status}
                  </span>
                  <span className="text-slate-500">
                    {new Date(item.created_at).toLocaleTimeString()}
                  </span>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
