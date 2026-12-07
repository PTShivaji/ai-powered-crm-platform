import { Copy, FlaskConical, Sparkles } from "lucide-react";
import { useState } from "react";
import type { AIMode } from "../types";

const DEMO_PREFIX = /^\[Demo mode[^\]]*\]\s*/;

/** Renders an AI answer with a clear live/demo label and a copy button. */
export function AIResult({ text, mode, title }: { text: string; mode: AIMode; title?: string }) {
  const [copied, setCopied] = useState(false);
  const body = text.replace(DEMO_PREFIX, "").replace(/\n*\[Demo mode[^\]]*\]\s*$/, "");

  async function copy() {
    try {
      await navigator.clipboard.writeText(title ? `${title}\n\n${body}` : body);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      /* clipboard unavailable */
    }
  }

  return (
    <div className="rounded-md border border-slate-200 bg-slate-50">
      <div className="flex items-center justify-between border-b border-slate-200 px-3 py-1.5">
        {mode === "live" ? (
          <span className="inline-flex items-center gap-1 text-xs font-medium text-brand-700">
            <Sparkles className="h-3.5 w-3.5" /> AI generated
          </span>
        ) : (
          <span className="inline-flex items-center gap-1 text-xs font-medium text-amber-700" title="No LLM API key configured: deterministic rule-based response">
            <FlaskConical className="h-3.5 w-3.5" /> Demo mode · deterministic response
          </span>
        )}
        <button onClick={copy} className="inline-flex items-center gap-1 text-xs text-slate-500 hover:text-slate-700">
          <Copy className="h-3.5 w-3.5" /> {copied ? "Copied" : "Copy"}
        </button>
      </div>
      {title && <p className="px-3 pt-3 text-sm font-semibold text-slate-900">{title}</p>}
      <p className="px-3 py-3 text-sm leading-relaxed whitespace-pre-wrap text-slate-700">{body}</p>
    </div>
  );
}
