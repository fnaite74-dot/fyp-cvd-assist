"use client";

import { useEffect, useState } from "react";
import { getHealth } from "@/lib/api";

type State = "checking" | "online" | "degraded" | "offline";

// Each state has a symbol AND a word, so meaning never depends on colour alone (WCAG 1.4.1).
const DISPLAY: Record<State, { symbol: string; label: string; detail: string; className: string }> = {
  checking: {
    symbol: "…",
    label: "Checking",
    detail: "Contacting the analysis server.",
    className: "border-control bg-page text-ink",
  },
  online: {
    symbol: "✓",
    label: "Online",
    detail: "The analysis server is ready.",
    className: "border-ok-line bg-ok-bg text-ok-fg",
  },
  degraded: {
    symbol: "!",
    label: "Limited",
    detail: "The server is running but its database is unavailable.",
    className: "border-notice-line bg-notice-bg text-notice-fg",
  },
  offline: {
    symbol: "✕",
    label: "Offline",
    detail: "The analysis server could not be reached. Is the backend running?",
    className: "border-error-line bg-error-bg text-error-fg",
  },
};

export default function BackendStatus() {
  const [state, setState] = useState<State>("checking");

  useEffect(() => {
    let cancelled = false;
    getHealth()
      .then((h) => !cancelled && setState(h.status === "ok" ? "online" : "degraded"))
      .catch(() => !cancelled && setState("offline"));
    return () => {
      cancelled = true;
    };
  }, []);

  const d = DISPLAY[state];
  return (
    // role="status" makes screen readers announce the change from "Checking" to the result.
    <div role="status" className="flex items-start gap-2 text-sm text-body">
      {/* Small round marker with the symbol; the label and sentence carry the meaning. */}
      <span aria-hidden="true" className={`flex h-5 w-5 shrink-0 items-center justify-center rounded-full border text-xs font-bold ${d.className}`}>
        {d.symbol}
      </span>
      <p>
        <span className="font-semibold text-ink">Server status: {d.label}.</span> <span className="text-muted">{d.detail}</span>
      </p>
    </div>
  );
}
