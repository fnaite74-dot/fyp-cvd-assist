"use client";

import { useEffect, useState } from "react";
import { ApiError, deleteAllResults, deleteResult, listResults, type SavedResult, type ServiceName } from "@/lib/api";
import { forgetSessionId, storedSessionId } from "@/lib/session";

type Colour = { name: string; family: string; hex: string; rgb: number[]; percentage?: number };
// Shapes guaranteed by the server's allow-list schemas (backend/app/api/results.py).
type ColourIdData = { colours: Colour[]; other_percentage: number };
type ClothingData = {
  profile: string;
  segmentation: string;
  garment_colour: Colour | null;
  suggestions: (Colour & { rule: string; warning: string | null })[];
};
type ChartData = {
  palette_method: string;
  colours: Colour[];
  pairs: { a: Colour; b: Colour; flagged_for: string[] }[];
};
type ScreeningData = { outcome: string; text: string; suggested_profile: string | null };
type Loaded = { results: SavedResult[]; error: string | null };

const SECTIONS: { service: ServiceName; title: string }[] = [
  { service: "color_id", title: "Colour identification" },
  { service: "clothing", title: "Clothing matching" },
  { service: "chart_check", title: "Map and chart check" },
  { service: "screening", title: "Colour vision screening" },
];
const CVD_LABELS: Record<string, string> = {
  none: "None", protan: "Protan (red-weak)", deutan: "Deutan (green-weak)", tritan: "Tritan (blue-weak)",
};

function when(iso: string): string {
  return new Date(iso).toLocaleString("en-GB", { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });
}

/** A colour written out in text; the swatch is decorative. */
function ColourLine({ c }: { c: Colour }) {
  return (
    <span className="inline-flex flex-wrap items-center gap-2">
      <span aria-hidden="true" className="inline-block h-5 w-5 shrink-0 rounded-sm border-2 border-body shadow-[inset_0_0_0_2px_#fff]" style={{ backgroundColor: c.hex }} />
      <span className="font-medium capitalize">{c.name}</span>
      <span>(a shade of {c.family})</span>
      <code className="font-mono">{c.hex}</code>
      {c.percentage !== undefined && <span>{c.percentage}%</span>}
    </span>
  );
}

function ResultBody({ r }: { r: SavedResult }) {
  if (r.service === "screening") {
    const d = r.data as unknown as ScreeningData;
    return (
      <div className="flex flex-col gap-1">
        <p className="text-ink">{d.text}</p>
        <p className="text-sm text-body">
          Suggested profile: {d.suggested_profile ? CVD_LABELS[d.suggested_profile] ?? d.suggested_profile : "none suggested"}
        </p>
        <p className="text-sm text-body">Not a medical diagnosis.</p>
      </div>
    );
  }
  if (r.service === "color_id") {
    const d = r.data as unknown as ColourIdData;
    return (
      <ul className="flex flex-col gap-1">
        {d.colours.map((c, i) => <li key={i}><ColourLine c={c} /></li>)}
      </ul>
    );
  }
  if (r.service === "clothing") {
    const d = r.data as unknown as ClothingData;
    return (
      <div className="flex flex-col gap-2">
        {d.garment_colour && <p>Garment: <ColourLine c={d.garment_colour} /></p>}
        <p className="text-sm text-body">Profile: {CVD_LABELS[d.profile] ?? d.profile}</p>
        <ul className="flex flex-col gap-1">
          {d.suggestions.map((s, i) => (
            <li key={i}>
              <span className="capitalize text-body">{s.rule}: </span><ColourLine c={s} />
              {s.warning && <span className="block text-sm text-notice-fg"><span aria-hidden="true">⚠ </span>{s.warning}</span>}
            </li>
          ))}
        </ul>
      </div>
    );
  }
  const d = r.data as unknown as ChartData;
  const pairs = d.pairs;
  return (
    <div className="flex flex-col gap-2">
      {d.palette_method === "approximate_gradient" && <p className="text-sm text-body">Approximate colours (gradient chart)</p>}
      <ul className="flex flex-col gap-1">
        {d.colours.map((c, i) => <li key={i}><ColourLine c={c} /></li>)}
      </ul>
      {pairs.length === 0 ? (
        <p className="text-body">No colour pairs were flagged.</p>
      ) : (
        <ul className="flex flex-col gap-1">
          {pairs.map((p, i) => (
            <li key={i} className="text-body">
              <span aria-hidden="true">⚠ </span>
              <span className="capitalize">{p.a.name}</span> ({p.a.hex}) and <span className="capitalize">{p.b.name}</span> ({p.b.hex})
              {" "}may look too similar for: {p.flagged_for.map((t) => CVD_LABELS[t] ?? t).join(", ")}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

/** Load this browser's saved results. No session is created just by visiting. */
async function loadResults(): Promise<Loaded> {
  const sid = storedSessionId();
  if (!sid) return { results: [], error: null }; // nothing saved yet in this browser
  try {
    return { results: await listResults(sid), error: null };
  } catch (err) {
    if (err instanceof ApiError && err.status === 404) {
      forgetSessionId(); // the session no longer exists on the server
      return { results: [], error: null };
    }
    return { results: [], error: err instanceof ApiError ? err.message : "Your saved results could not be loaded." };
  }
}

/** Saved results of all services in one place; delete one or all. No charts, filters or extras. */
export default function Dashboard() {
  const [results, setResults] = useState<SavedResult[]>([]);
  const [status, setStatus] = useState<"loading" | "ready" | "error">("loading");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [confirmAll, setConfirmAll] = useState(false);

  useEffect(() => {
    // State is only set in the promise callback, after loading finishes.
    let cancelled = false;
    loadResults().then(({ results: rs, error: err }) => {
      if (cancelled) return;
      setResults(rs);
      setError(err ?? "");
      setStatus(err ? "error" : "ready");
    });
    return () => {
      cancelled = true;
    };
  }, []);

  async function removeOne(r: SavedResult) {
    const sid = storedSessionId();
    if (!sid) return;
    try {
      await deleteResult(sid, r.id);
      setResults((rs) => rs.filter((x) => x.id !== r.id));
      setNotice(`Deleted the result saved ${when(r.created_at)}.`);
    } catch (err) {
      setNotice(err instanceof ApiError ? err.message : "The result could not be deleted.");
    }
  }

  async function removeAll() {
    const sid = storedSessionId();
    setConfirmAll(false);
    if (!sid) return;
    try {
      const { deleted } = await deleteAllResults(sid);
      setResults([]);
      setNotice(`Deleted all saved results (${deleted}).`);
    } catch (err) {
      setNotice(err instanceof ApiError ? err.message : "The results could not be deleted.");
    }
  }

  return (
    <div className="flex flex-col gap-6">
      <p className="rounded-md border border-line bg-white p-3 text-sm text-body">
        <span aria-hidden="true">🔒 </span>Only results you chose to save are shown here. They contain colour names,
        codes and numbers; images are never stored. No account is used: your results are linked to this browser
        only, through an anonymous ID. Your name stays in this browser only.
      </p>

      <div aria-live="polite">{notice && <p role="status" className="font-medium text-ink">{notice}</p>}</div>

      {status === "loading" && <p role="status">Loading your saved results…</p>}
      {status === "error" && (
        <p role="alert" className="rounded-lg border-2 border-error-line bg-error-bg p-3 font-medium text-error-fg">
          <span aria-hidden="true">✕ </span><strong>Error:</strong>{" "}{error}
        </p>
      )}

      {status === "ready" && results.length === 0 && (
        // Empty state as a dashed box (wireframe W6); wording unchanged.
        <p className="rounded-md border-2 border-dashed border-control bg-white px-4 py-10 text-center font-medium text-body">You have no saved results yet. Use &ldquo;Save this result to my dashboard&rdquo; on any service page.</p>
      )}

      {status === "ready" && results.length > 0 && (
        // "Delete all" on the right (wireframe W6).
        <div className="flex flex-col items-end gap-2">
          {!confirmAll ? (
            <button type="button" onClick={() => setConfirmAll(true)}
              className="rounded-md border border-control bg-white px-4 py-2 font-semibold text-ink hover:bg-line focus-visible:outline focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-brand">
              Delete all results
            </button>
          ) : (
            <div role="group" aria-label="Confirm deleting all results" className="flex flex-wrap items-center gap-3 rounded-md border-2 border-error-line bg-error-bg p-3">
              <span className="font-medium text-error-fg">Delete all {results.length} saved results? This cannot be undone.</span>
              <button type="button" onClick={removeAll} autoFocus
                className="rounded-md bg-error-fg px-4 py-2 font-semibold text-white hover:bg-[#6b2800] focus-visible:outline focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-brand">
                Yes, delete all
              </button>
              <button type="button" onClick={() => setConfirmAll(false)}
                className="rounded-md border border-control bg-white px-4 py-2 font-semibold text-ink hover:bg-page focus-visible:outline focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-brand">
                Cancel
              </button>
            </div>
          )}
        </div>
      )}

      {status === "ready" && SECTIONS.map(({ service, title }) => {
        const items = results.filter((r) => r.service === service);
        return (
          <section key={service} aria-labelledby={`sec-${service}`} className="flex flex-col gap-3 rounded-lg border border-line bg-white p-4 sm:p-5">
            <h2 id={`sec-${service}`} className="text-lg font-bold tracking-tight text-ink">{title} ({items.length})</h2>
            {items.length === 0 ? (
              <p className="text-sm text-muted">No saved results.</p>
            ) : (
              <ul className="flex flex-col gap-3">
                {items.map((r) => (
                  // One row per result (wireframe W6): date, summary, Delete on the right; stacked on a phone.
                  <li key={r.id} className="flex flex-col gap-3 rounded-md border border-control bg-white p-4 text-sm sm:flex-row sm:items-start">
                    <h3 className="font-semibold text-ink sm:w-44 sm:shrink-0">Saved {when(r.created_at)}</h3>
                    <div className="min-w-0 flex-1">
                      <ResultBody r={r} />
                    </div>
                    <button type="button" onClick={() => removeOne(r)} aria-label={`Delete ${title} result saved ${when(r.created_at)}`}
                      className="self-start rounded-md border border-control bg-page px-4 py-1.5 text-sm font-semibold text-ink hover:bg-line focus-visible:outline focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-brand">
                      Delete
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </section>
        );
      })}
    </div>
  );
}
