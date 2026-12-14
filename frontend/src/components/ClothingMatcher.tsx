"use client";

import { useEffect, useId, useRef, useState } from "react";
import { analyzeClothing, ApiError, type ClothingResponse, type Profile } from "@/lib/api";
import { prepareImage, type PreparedImage } from "@/lib/prepareImage";
import { useStoredProfile } from "@/lib/profile";
import ColourDetails from "./ColourDetails";
import DetectedAreaView from "./DetectedAreaView";
import ImageUpload from "./ImageUpload";
import SaveResultButton from "./SaveResultButton";
import SuggestionCard from "./SuggestionCard";

type Status = "idle" | "preparing" | "ready" | "analysing" | "done" | "error";

const PROFILE_OPTIONS: { value: Profile; label: string }[] = [
  { value: "none", label: "None / skip (no warnings)" },
  { value: "protan", label: "Protan (red-weak)" },
  { value: "deutan", label: "Deutan (green-weak)" },
  { value: "tritan", label: "Tritan (blue-weak)" },
];

/** Clothing colour matching in 3 steps: choose a photo, choose options and analyse, read results. */
export default function ClothingMatcher() {
  const [prepared, setPrepared] = useState<PreparedImage | null>(null);
  // Starting value: the profile saved on the screening page, if any. The user's choice here wins.
  const storedProfile = useStoredProfile();
  const [chosenProfile, setProfile] = useState<Profile | null>(null);
  const profile: Profile = chosenProfile ?? storedProfile ?? "none";
  const [wholeImage, setWholeImage] = useState(false);
  const [result, setResult] = useState<ClothingResponse | null>(null);
  const [status, setStatus] = useState<Status>("idle");
  const [error, setError] = useState("");
  const [elapsed, setElapsed] = useState<number | null>(null);
  const resultsHeading = useRef<HTMLHeadingElement>(null);
  const requestId = useRef(0); // a slow old reply must not overwrite a newer one
  const profileId = useId();
  const profileHelpId = useId();
  const wholeId = useId();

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

  async function analyse(useWhole: boolean = wholeImage) {
    if (!prepared) return;
    const id = ++requestId.current;
    setResult(null);
    setError("");
    setStatus("analysing");
    const start = performance.now();
    try {
      const r = await analyzeClothing(prepared.upload, profile, useWhole);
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
  const warnings = result?.suggestions.filter((s) => s.warning).length ?? 0;

  return (
    <div className="flex flex-col gap-6">
      {/* Wide screens (wireframe W3): upload on the left; tips, options and the button on the right.
          The reading and keyboard order stays tips, step 1, step 2; only the grid places them. */}
      <div className="grid grid-cols-1 items-start gap-6 lg:grid-cols-2 lg:grid-rows-[auto_1fr]">
      <aside className="rounded-md border border-line bg-page p-4 text-sm text-body lg:col-start-2 lg:row-start-1">
        <p className="font-semibold text-ink">
          <span aria-hidden="true">💡 </span>Tips for a good result
        </p>
        <ul className="mt-1 list-disc pl-5">
          <li>Lay the garment flat or hang it in the middle of the photo, on a plain background.</li>
          <li>Colours are described as they appear in the photo; shadows or coloured light change them.</li>
          <li>Patterned clothes: only the largest colour is used.</li>
        </ul>
      </aside>

      <section aria-labelledby="c-step1" className="flex flex-col gap-3 rounded-lg border border-line bg-white p-5 sm:p-6 lg:col-start-1 lg:row-span-2 lg:row-start-1">
        <h2 id="c-step1" className="text-xl font-bold tracking-tight text-ink">
          Step 1: Choose a photo of the garment
        </h2>
        <ImageUpload onFileSelected={handleFile} showPreview={true} />
        {prepared?.resized && (
          <p className="text-sm text-body">
            Your photo was reduced to {prepared.width} × {prepared.height} pixels in your browser before sending, to save data.
          </p>
        )}
      </section>

      <section aria-labelledby="c-step2" className="flex flex-col gap-4 rounded-lg border border-line bg-white p-5 sm:p-6 lg:col-start-2 lg:row-start-2">
        <h2 id="c-step2" className="text-xl font-bold tracking-tight text-ink">
          Step 2: Options and analyse
        </h2>
        <div className="flex flex-col gap-1">
          <label htmlFor={profileId} className="font-medium text-ink">
            Colour vision profile (optional)
          </label>
          <select
            id={profileId}
            value={profile}
            onChange={(e) => setProfile(e.target.value as Profile)}
            aria-describedby={profileHelpId}
            className="w-full max-w-sm rounded-md border border-control bg-white px-3 py-2 text-ink focus-visible:outline focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-brand"
          >
            {PROFILE_OPTIONS.map((o) => (
              <option key={o.value} value={o.value}>
                {o.label}
              </option>
            ))}
          </select>
          <p id={profileHelpId} className="text-sm text-body">
            If you know your type of colour vision deficiency, choose it to get a warning when a suggested
            colour may look too similar to your garment. This is not a diagnosis. You can skip it.
          </p>
        </div>
        <div className="flex items-start gap-2">
          <input
            id={wholeId}
            type="checkbox"
            checked={wholeImage}
            onChange={(e) => setWholeImage(e.target.checked)}
            className="mt-1 h-5 w-5 accent-primary"
          />
          <label htmlFor={wholeId} className="text-ink">
            Use the whole image instead of detecting the garment
            <span className="block text-sm text-body">Choose this if the garment fills the photo, or if detection was wrong.</span>
          </label>
        </div>
        <button
          type="button"
          onClick={() => analyse()}
          disabled={!prepared || busy}
          className="self-start rounded-md bg-primary px-6 py-3 font-semibold text-white hover:bg-primary-dark focus-visible:outline focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-brand disabled:cursor-not-allowed disabled:bg-line disabled:text-body"
        >
          {status === "analysing" ? "Analysing…" : "Find matching colours"}
        </button>
        {!prepared && status !== "preparing" && <p className="text-sm text-body">Choose a photo first.</p>}
        <div aria-live="polite">
          {status === "preparing" && <p role="status">Opening the photo…</p>}
          {status === "analysing" && (
            <p role="status" className="text-body">
              <span aria-hidden="true">⏳ </span>Finding the garment and its colour. This usually takes a few seconds.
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
      </div>

      {result && prepared && (
        <section aria-labelledby="c-results" className="flex flex-col gap-6 rounded-lg border border-line bg-white p-5 sm:p-6">
          <h2 id="c-results" ref={resultsHeading} tabIndex={-1} className="text-xl font-bold tracking-tight text-ink focus:outline-none">
            Step 3: Results
          </h2>

          <div className="flex flex-col gap-3 rounded-md border border-line bg-page p-4">
            <h3 className="text-lg font-semibold text-ink">Detected area</h3>
            <div className="flex flex-col gap-4 md:flex-row md:items-start md:justify-between">
            <DetectedAreaView
              image={prepared.image}
              width={prepared.width}
              height={prepared.height}
              maskPng={result.mask_png}
              garmentShare={result.garment_share}
              segmentation={result.segmentation}
            />
            {result.segmentation === "grabcut" && (
              <button
                type="button"
                onClick={() => {
                  setWholeImage(true);
                  analyse(true);
                }}
                disabled={busy}
                className="shrink-0 self-start rounded-md border border-control bg-white px-4 py-2 font-semibold text-ink hover:bg-line focus-visible:outline focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-brand"
              >
                Wrong area? Use the whole image instead
              </button>
            )}
            </div>
          </div>

          {result.garment_colour ? (
            <>
              <div className="flex flex-col gap-3 rounded-md border border-line bg-page p-4">
                <h3 className="text-lg font-semibold text-ink">Garment colour</h3>
                <div className="rounded-md border border-line bg-white p-4">
                  <ColourDetails colour={result.garment_colour} percentage={result.garment_colour.percentage} headingLevel="h4" />
                  <p className="mt-2 text-sm text-body">Share = part of the detected garment area with this colour.</p>
                </div>
              </div>

              <div className="flex flex-col gap-3">
                <h3 className="text-lg font-semibold text-ink">
                  Suggested colours ({result.suggestions.length})
                </h3>
                <p className="text-body">
                  Suggestions follow simple colour-wheel rules, shown lighter or darker than your garment for
                  contrast. They are ideas, not fashion rules.
                  {result.profile !== "none" &&
                    ` Checked for ${PROFILE_OPTIONS.find((o) => o.value === result.profile)?.label}: ${warnings} ${warnings === 1 ? "warning" : "warnings"}.`}
                </p>
                {/* Five cards in a row on wide screens (wireframe W3), two per row on tablets, one on a phone. */}
                <ol className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
                  {result.suggestions.map((s, i) => (
                    <li key={`${s.hex}-${i}`} className="flex flex-col rounded-md border border-control bg-white p-3">
                      <SuggestionCard s={s} garmentHex={result.garment_colour!.hex} />
                    </li>
                  ))}
                </ol>
              </div>
            </>
          ) : (
            <p>No visible colour was found in the garment area. Try another photo.</p>
          )}
          {elapsed !== null && <p className="text-sm text-muted">Analysed in {elapsed.toFixed(1)} seconds.</p>}
          {result.garment_colour && (
            <SaveResultButton
              service="clothing"
              data={{
                profile: result.profile,
                segmentation: result.segmentation,
                garment_colour: (({ name, family, hex, rgb }) => ({ name, family, hex, rgb }))(result.garment_colour),
                suggestions: result.suggestions.map(({ name, family, hex, rgb, rule, warning }) => ({ name, family, hex, rgb, rule, warning })),
              }}
            />
          )}
        </section>
      )}
    </div>
  );
}
