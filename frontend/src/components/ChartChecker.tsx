"use client";

import { useEffect, useId, useRef, useState } from "react";
import { analyzeChart, ApiError, type ChartResponse, type CvdType } from "@/lib/api";
import { prepareImage, type PreparedImage } from "@/lib/prepareImage";
import { useStoredProfile } from "@/lib/profile";
import ImageUpload from "./ImageUpload";
import SaveResultButton from "./SaveResultButton";

type Status = "idle" | "preparing" | "ready" | "analysing" | "done" | "error";

const TYPES: { value: CvdType; label: string }[] = [
  { value: "protan", label: "Protan (red-weak)" },
  { value: "deutan", label: "Deutan (green-weak)" },
  { value: "tritan", label: "Tritan (blue-weak)" },
];
const typeLabel = (t: CvdType) => TYPES.find((x) => x.value === t)?.label ?? t;

/** Draws the user's own image (already in browser memory) on a canvas. */
function OriginalView({ image, width, height }: { image: HTMLImageElement; width: number; height: number }) {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const ctx = ref.current?.getContext("2d");
    if (!ctx) return;
    ctx.clearRect(0, 0, width, height);
    ctx.drawImage(image, 0, 0, width, height);
  }, [image, width, height]);
  return (
    <canvas ref={ref} width={width} height={height} role="img" aria-label="Your original image"
      className="block h-auto w-full rounded-md border border-control bg-page" />
  );
}

function Swatch({ hex }: { hex: string }) {
  return <span aria-hidden="true" className="inline-block h-7 w-7 shrink-0 rounded-md border-2 border-body align-middle shadow-[inset_0_0_0_2px_#fff]" style={{ backgroundColor: hex }} />;
}

/** Map and chart check in 3 steps: choose an image, choose a type and analyse, read results. */
export default function ChartChecker() {
  const [prepared, setPrepared] = useState<PreparedImage | null>(null);
  // Starting value: the saved profile if it is a CVD type, otherwise deutan. The user's choice here wins.
  const storedProfile = useStoredProfile();
  const [chosenProfile, setProfile] = useState<CvdType | null>(null);
  const profile: CvdType = chosenProfile ?? (storedProfile && storedProfile !== "none" ? storedProfile : "deutan");
  const [result, setResult] = useState<ChartResponse | null>(null);
  const [status, setStatus] = useState<Status>("idle");
  const [error, setError] = useState("");
  const [elapsed, setElapsed] = useState<number | null>(null);
  const resultsHeading = useRef<HTMLHeadingElement>(null);
  const requestId = useRef(0); // a slow old reply must not overwrite a newer one
  const selectId = useId();
  const helpId = useId();

  useEffect(() => {
    if (status === "done") resultsHeading.current?.focus();
  }, [status]);

  async function handleFile(file: File) {
    const id = ++requestId.current;
    setPrepared(null);
    setResult(null);
    setError("");
    setStatus("preparing");
    try {
      const p = await prepareImage(file);
      if (id !== requestId.current) return;
      setPrepared(p);
      setStatus("ready");
    } catch (err) {
      if (id !== requestId.current) return;
      setError(err instanceof Error ? err.message : "The image could not be opened.");
      setStatus("error");
    }
  }

  async function analyse() {
    if (!prepared) return;
    const id = ++requestId.current;
    setResult(null);
    setError("");
    setStatus("analysing");
    const start = performance.now();
    try {
      const r = await analyzeChart(prepared.upload, profile);
      if (id !== requestId.current) return;
      setResult(r);
      setElapsed((performance.now() - start) / 1000);
      setStatus("done");
    } catch (err) {
      if (id !== requestId.current) return;
      setError(err instanceof ApiError ? err.message : "Something went wrong. Please try again.");
      setStatus("error");
    }
  }

  const busy = status === "preparing" || status === "analysing";

  return (
    <div className="flex flex-col gap-6">
      {/* Wide screens (wireframe W4): upload on the left; tips, view and the button on the right.
          The reading and keyboard order stays tips, step 1, step 2; only the grid places them. */}
      <div className="grid grid-cols-1 items-start gap-6 lg:grid-cols-2 lg:grid-rows-[auto_1fr]">
      <aside className="rounded-md border border-line bg-page p-4 text-sm text-body lg:col-start-2 lg:row-start-1">
        <p className="font-semibold text-ink">
          <span aria-hidden="true">💡 </span>Before you start
        </p>
        <ul className="mt-1 list-disc pl-5">
          <li>A PNG screenshot works best. Very thin lines (1 pixel) and line charts saved as JPEG may be missed.</li>
          <li>Grey, black and white are not checked (they are treated as background, text and gridlines).</li>
          <li>The simulation shows the strongest form of each type. This is an aid, not a diagnosis.</li>
        </ul>
      </aside>

      <section aria-labelledby="h-step1" className="flex flex-col gap-3 rounded-lg border border-line bg-white p-5 sm:p-6 lg:col-start-1 lg:row-span-2 lg:row-start-1">
        <h2 id="h-step1" className="text-xl font-bold tracking-tight text-ink">Step 1: Choose a map or chart image</h2>
        <ImageUpload onFileSelected={handleFile} showPreview={true} />
        {prepared?.resized && (
          <p className="text-sm text-body">
            Your image was reduced to {prepared.width} × {prepared.height} pixels in your browser before sending, to save data.
          </p>
        )}
      </section>

      <section aria-labelledby="h-step2" className="flex flex-col gap-4 rounded-lg border border-line bg-white p-5 sm:p-6 lg:col-start-2 lg:row-start-2">
        <h2 id="h-step2" className="text-xl font-bold tracking-tight text-ink">Step 2: Choose a view and check</h2>
        <div className="flex flex-col gap-1">
          <label htmlFor={selectId} className="font-medium text-ink">Show the simulated view for</label>
          <select
            id={selectId}
            value={profile}
            onChange={(e) => setProfile(e.target.value as CvdType)}
            aria-describedby={helpId}
            className="w-full max-w-sm rounded-md border border-control bg-white px-3 py-2 text-ink focus-visible:outline focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-brand"
          >
            {TYPES.map((t) => (
              <option key={t.value} value={t.value}>{t.label}</option>
            ))}
          </select>
          <p id={helpId} className="text-sm text-body">
            This only changes the picture shown next to your image. Colour pairs are checked for all three types.
          </p>
        </div>
        <button
          type="button"
          onClick={analyse}
          disabled={!prepared || busy}
          className="self-start rounded-md bg-primary px-6 py-3 font-semibold text-white hover:bg-primary-dark focus-visible:outline focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-brand disabled:cursor-not-allowed disabled:bg-line disabled:text-body"
        >
          {status === "analysing" ? "Checking…" : "Check the colours"}
        </button>
        {!prepared && status !== "preparing" && <p className="text-sm text-body">Choose an image first.</p>}
        <div aria-live="polite">
          {status === "preparing" && <p role="status">Opening the image…</p>}
          {status === "analysing" && (
            <p role="status" className="text-body"><span aria-hidden="true">⏳ </span>Checking the colours. This usually takes a few seconds.</p>
          )}
        </div>
        {status === "error" && (
          <p role="alert" className="rounded-lg border-2 border-error-line bg-error-bg p-3 font-medium text-error-fg">
            <span aria-hidden="true">✕ </span><strong>Error:</strong>{" "}{error}
          </p>
        )}
      </section>
      </div>

      {result && prepared && (
        <section aria-labelledby="h-results" className="flex flex-col gap-6 rounded-lg border border-line bg-white p-5 sm:p-6">
          <h2 id="h-results" ref={resultsHeading} tabIndex={-1} className="text-xl font-bold tracking-tight text-ink focus:outline-none">
            Step 3: Results
          </h2>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <figure className="flex flex-col gap-2">
              <OriginalView image={prepared.image} width={prepared.width} height={prepared.height} />
              <figcaption className="font-medium text-ink">Original</figcaption>
            </figure>
            <figure className="flex flex-col gap-2">
              {/* eslint-disable-next-line @next/next/no-img-element -- in-memory data URL from the server */}
              <img src={result.simulated_png} alt={`Simulated view for ${typeLabel(result.profile)}`}
                className="block h-auto w-full rounded-md border border-control bg-page" />
              <figcaption className="font-medium text-ink">Simulated: {typeLabel(result.profile)}</figcaption>
            </figure>
          </div>

          {/* Colours found and flagged pairs side by side on wide screens (wireframe W4). */}
          <div className="grid grid-cols-1 items-start gap-4 lg:grid-cols-2">
          <div className="flex flex-col gap-2 rounded-md border border-line bg-page p-4">
            <h3 className="text-lg font-semibold text-ink">
              {result.palette_method === "approximate_gradient" ? "Approximate colours (gradient chart)" : "Colours found"} (
              {result.colours.length})
            </h3>
            {result.palette_method === "approximate_gradient" && (
              <p className="rounded-md border-2 border-dashed border-notice-line bg-notice-bg p-3 text-sm text-notice-fg">
                <span aria-hidden="true">≈ </span>This chart uses colour gradients, so no exact colours could be counted.
                These are representative shades found by grouping similar colours. They are approximate, and a
                shade may be a blend of neighbouring colours.
              </p>
            )}
            {result.colours.length === 0 ? (
              <p className="text-body">No coloured areas were found (only greys, black or white, or lines too thin to detect).</p>
            ) : (
              <ul className="flex flex-col divide-y divide-line rounded-md border border-line bg-white text-sm">
                {result.colours.map((c) => (
                  <li key={c.hex} className="flex flex-wrap items-center gap-x-2 gap-y-1 px-3 py-2 text-body">
                    <Swatch hex={c.hex} />
                    <span className="font-medium capitalize">{c.name}</span>
                    <span>(a shade of {c.family})</span>
                    <code className="font-mono">{c.hex}</code>
                    <span>{c.percentage}% of the image</span>
                  </li>
                ))}
              </ul>
            )}
          </div>

          <div className="flex flex-col gap-3 rounded-md border border-line bg-page p-4">
            <h3 className="text-lg font-semibold text-ink">Colour pairs that may look too similar ({result.pairs.length})</h3>
            {result.message && <p className="rounded-md border-2 border-dashed border-control bg-white p-4 text-center font-medium text-body">{result.message}</p>}
            {result.pairs.length > 0 && (
              <ol className="flex flex-col gap-3">
                {result.pairs.map((p, i) => (
                  <li key={`${p.a.hex}-${p.b.hex}-${i}`} className="rounded-md border border-line bg-white p-4">
                    <p className="flex flex-wrap items-center gap-2 font-semibold text-ink">
                      <Swatch hex={p.a.hex} /> <span className="capitalize">{p.a.name}</span> <code className="font-mono font-normal">{p.a.hex}</code>
                      <span>and</span>
                      <Swatch hex={p.b.hex} /> <span className="capitalize">{p.b.name}</span> <code className="font-mono font-normal">{p.b.hex}</code>
                    </p>
                    <p className="mt-1 text-body">
                      <span aria-hidden="true">⚠ </span>May look too similar for:{" "}
                      {/* Each type as a small bordered label (wireframe W4); the words are unchanged. */}
                      {p.flagged_for.map((t, j) => (
                        <span key={t}>
                          {j > 0 && <span className="sr-only">, </span>}
                          <strong className="mr-1 inline-block rounded-md border border-control bg-white px-2 py-0.5 text-sm text-ink">{typeLabel(t)}</strong>
                        </span>
                      ))}
                    </p>
                    <p className="mt-1 text-sm text-body">
                      Difference (ΔE00): original {p.original_de00}; simulated protan {p.simulated_de00.protan}, deutan{" "}
                      {p.simulated_de00.deutan}, tritan {p.simulated_de00.tritan}. Lower means harder to tell apart.
                    </p>
                  </li>
                ))}
              </ol>
            )}
          </div>
          </div>

          {result.suggestions.length > 0 && (
            <div className="flex flex-col gap-2 rounded-md border border-line bg-page p-4">
              <h3 className="text-lg font-semibold text-ink">Suggestions</h3>
              <ul className="list-disc pl-5 text-body">
                {result.suggestions.map((s) => <li key={s}>{s}</li>)}
              </ul>
            </div>
          )}
          {elapsed !== null && <p className="text-sm text-muted">Checked in {elapsed.toFixed(1)} seconds.</p>}
          {result.colours.length > 0 && (
            <SaveResultButton
              service="chart_check"
              data={{
                palette_method: result.palette_method,
                colours: result.colours.map(({ name, family, hex, rgb, percentage }) => ({ name, family, hex, rgb, percentage })),
                pairs: result.pairs.map(({ a, b, original_de00, simulated_de00, flagged_for }) => ({ a, b, original_de00, simulated_de00, flagged_for })),
              }}
            />
          )}
        </section>
      )}
    </div>
  );
}
