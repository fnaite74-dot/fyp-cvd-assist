"use client";

import { useEffect, useRef, useState } from "react";
import { analyzeImage, ApiError, type AnalyzeResponse } from "@/lib/api";
import { prepareImage, type PreparedImage } from "@/lib/prepareImage";
import ColourDetails from "./ColourDetails";
import ImageColourPicker from "./ImageColourPicker";
import ImageUpload from "./ImageUpload";
import SaveResultButton from "./SaveResultButton";

type Status = "idle" | "preparing" | "ready" | "analysing" | "done" | "error";

/** Colour identification in 3 steps: choose an image, analyse, read the results. */
export default function ColourIdentifier() {
  const [prepared, setPrepared] = useState<PreparedImage | null>(null);
  const [result, setResult] = useState<AnalyzeResponse | null>(null);
  const [status, setStatus] = useState<Status>("idle");
  const [error, setError] = useState("");
  const [elapsed, setElapsed] = useState<number | null>(null);
  const resultsHeading = useRef<HTMLHeadingElement>(null);
  // Each new image or request gets a number, so a slow old reply cannot overwrite a newer one.
  const requestId = useRef(0);

  // Move keyboard and screen-reader focus to the results when they arrive.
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
      const r = await analyzeImage(prepared.upload);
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
      <aside className="rounded-md border border-line bg-page p-4 text-sm text-body">
        <p className="font-semibold text-ink">
          <span aria-hidden="true">💡 </span>About lighting
        </p>
        <p className="mt-1">
          Colours are described as they appear in the photo. Shadows, dim light or coloured
          lamps can change the result; for example, a white shirt in shade can look grey.
          For the best result, use daylight and avoid strong shadows.
        </p>
      </aside>

      <section aria-labelledby="step1" className="flex flex-col gap-3 rounded-lg border border-line bg-white p-5 sm:p-6">
        <h2 id="step1" className="text-xl font-bold tracking-tight text-ink">
          Step 1: Choose an image
        </h2>
        <ImageUpload onFileSelected={handleFile} showPreview={false} />
        {prepared?.resized && (
          <p className="text-sm text-body">
            Your image was reduced to {prepared.width} × {prepared.height} pixels in your browser
            before sending, to save data.
          </p>
        )}
      </section>

      <section aria-labelledby="step2" className="flex flex-col gap-3 rounded-lg border border-line bg-white p-5 sm:p-6">
        <h2 id="step2" className="text-xl font-bold tracking-tight text-ink">
          Step 2: Analyse
        </h2>
        <button
          type="button"
          onClick={analyse}
          disabled={!prepared || busy}
          className="self-start rounded-md bg-primary px-6 py-3 font-semibold text-white hover:bg-primary-dark focus-visible:outline focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-brand disabled:cursor-not-allowed disabled:bg-line disabled:text-body"
        >
          {status === "analysing" ? "Analysing…" : "Find the main colours"}
        </button>
        {!prepared && status !== "preparing" && (
          <p className="text-sm text-body">Choose an image first.</p>
        )}
        <div aria-live="polite">
          {status === "preparing" && <p role="status">Opening the image…</p>}
          {status === "analysing" && (
            <p role="status" className="text-body">
              <span aria-hidden="true">⏳ </span>Analysing the colours. This usually takes a few seconds.
            </p>
          )}
        </div>
        {status === "error" && (
          <p role="alert" className="rounded-lg border-2 border-error-line bg-error-bg p-3 font-medium text-error-fg">
            <span aria-hidden="true">✕ </span><strong>Error:</strong>{" "}
            {error}
          </p>
        )}
      </section>

      {/* Wide screens: the image with the colour picker on the left, the detected colours on the right
          (wireframe W2). The picker still appears as soon as an image is ready, before analysing. */}
      {(prepared || result) && (
        <div className="grid grid-cols-1 items-start gap-6 lg:grid-cols-2">
          {prepared && (
            <section aria-labelledby="picker" className={`flex flex-col gap-3 rounded-lg border border-line bg-white p-5 sm:p-6 ${result ? "" : "lg:col-span-2"}`}>
              <h2 id="picker" className="text-xl font-bold tracking-tight text-ink">
                Identify a colour at one point
              </h2>
              <ImageColourPicker image={prepared.image} width={prepared.width} height={prepared.height} />
            </section>
          )}
          {result && (
            <section aria-labelledby="results" className="flex flex-col gap-4 rounded-lg border border-line bg-white p-5 sm:p-6">
              <h2 id="results" ref={resultsHeading} tabIndex={-1} className="text-xl font-bold tracking-tight text-ink focus:outline-none">
                Step 3: Results — {result.colours.length} main {result.colours.length === 1 ? "colour" : "colours"}
              </h2>
              {result.colours.length === 0 ? (
                <p>No visible colours were found. The image may be fully transparent.</p>
              ) : (
                <ol className="flex flex-col gap-3">
                  {result.colours.map((c, i) => (
                    <li key={`${c.hex}-${i}`} className="rounded-md border border-line bg-white p-4">
                      <ColourDetails colour={c} percentage={c.percentage} />
                    </li>
                  ))}
                </ol>
              )}
              {result.other_percentage > 0 && (
                <p className="text-body">
                  Other small areas (each under 2% of the image): {result.other_percentage}% in total.
                </p>
              )}
              {elapsed !== null && (
                <p className="text-sm text-muted">Analysed in {elapsed.toFixed(1)} seconds.</p>
              )}
              {result.colours.length > 0 && (
                <SaveResultButton
                  service="color_id"
                  data={{
                    colours: result.colours.map(({ name, family, hex, rgb, percentage }) => ({ name, family, hex, rgb, percentage })),
                    other_percentage: result.other_percentage,
                  }}
                />
              )}
            </section>
          )}
        </div>
      )}
    </div>
  );
}
