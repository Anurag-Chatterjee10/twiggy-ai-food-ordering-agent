import { useState } from "react";
import { ChevronDown, ChevronRight, Wrench, CheckCircle2, AlertTriangle } from "lucide-react";

export default function ToolTrace({ traces }) {
  const [open, setOpen] = useState(false);
  if (!traces?.length) return null;
  return (
    <div className="mb-2 rounded-xl border border-slate-700/80 bg-slate-900/90 text-xs overflow-hidden">
      <button onClick={() => setOpen(!open)} className="w-full flex items-center justify-between px-3 py-1.5 text-slate-300 hover:bg-slate-800/70">
        <span className="flex items-center gap-1.5"><Wrench className="w-3.5 h-3.5 text-orange-400" /> MCP Tools ({traces.length})</span>
        {open ? <ChevronDown className="w-3.5 h-3.5" /> : <ChevronRight className="w-3.5 h-3.5" />}
      </button>
      {open && (
        <div className="px-3 pb-2 space-y-1.5 border-t border-slate-800 pt-2">
          {traces.map((t, i) => (
            <div key={i} className="bg-slate-950/70 rounded-lg p-2 border border-slate-800">
              <div className="flex items-center justify-between font-mono">
                <span className="text-orange-300">{t.name}</span>
                <span className="flex items-center gap-1 text-[11px]">
                  {t.status === "ok" ? <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" /> : <AlertTriangle className="w-3.5 h-3.5 text-amber-400" />}
                  {t.status || "running"} {t.duration_ms != null ? `· ${t.duration_ms}ms` : ""}
                </span>
              </div>
              <pre className="text-[11px] text-slate-400 mt-1 whitespace-pre-wrap break-all">{JSON.stringify(t.arguments || {})}</pre>
              {t.summary && t.status !== "ok" && <div className="text-amber-300 mt-1">{t.summary}</div>}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
