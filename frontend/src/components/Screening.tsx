"use client";

import { useId, useRef, useState } from "react";
import { ApiError, scoreScreening, startScreening, type ScreeningResult, type ScreeningStart } from "@/lib/api";
import { PROFILE_LABELS, setProfile, useStoredProfile, type StoredProfile } from "@/lib/profile";
import SaveResultButton from "./SaveResultButton";

const DIGITS = [2, 3, 4, 5, 6, 7, 8, 9];
// Shown before the test starts, from the same wording the server returns with every result.
const DISCLAIMER =
  "This is not a medical diagnosis. It is a short screening on an uncalibrated screen and can be wrong. If you have concerns about your colour vision, please see an eye-care professional.";

function Disclaimer({ text = DISCLAIMER }: { text?: string }) {
  return (
    <p className="rounded-md border-2 border-control bg-page px-5 py-6 text-center font-semibold text-ink">
      <span aria-hidden="true">ⓘ </span>{text}
    </p>
  );
}

const button =
  "rounded-md px-4 py-2 font-semibold focus-visible:outline focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-brand";

/** Profile: shows the current one; set manually or skip. */
function ProfileControls() {
  const stored = useStoredProfile();
  const [choice, setChoice] = useState<StoredProfile | "">(""); // nothing chosen until the user picks one
  const [saved, setSaved] = useState("");
  const id = useId();
  return (
    <section aria-labelledby={`${id}-h`} className="flex flex-col gap-3 rounded-md border border-line bg-page p-4">
      <h2 id={`${id}-h`} className="text-lg font-semibold text-ink">My colour vision profile</h2>
      <p className="text-body">
        Current profile: <strong>{stored ? PROFILE_LABELS[stored] : "not set"}</strong>. It only sets starting values on
        the clothing and chart pages; you can always change them there.
      </p>
      <div className="flex flex-wrap items-end gap-3">
        <div className="flex flex-col gap-1">
          <label htmlFor={id} className="font-medium text-ink">Set my profile manually</label>
          <select id={id} value={choice} onChange={(e) => setChoice(e.target.value as StoredProfile | "")}
            className="rounded-md border border-control bg-white px-3 py-2 text-ink focus-visible:outline focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-brand">
            <option value="">Choose a profile...</option>
            {(Object.keys(PROFILE_LABELS) as StoredProfile[]).map((p) => <option key={p} value={p}>{PROFILE_LABELS[p]}</option>)}
          </select>
        </div>
        <button type="button" disabled={!choice}
          onClick={() => { if (!choice) return; setProfile(choice); setSaved(`Profile set to ${PROFILE_LABELS[choice]}.`); }}
          className={`${button} bg-primary text-white hover:bg-primary-dark disabled:cursor-not-allowed disabled:bg-line disabled:text-body`}>
          Set profile
        </button>
        <button type="button" onClick={() => { setProfile("none"); setSaved("Profile skipped (none)."); }}
          className={`${button} border border-control bg-white text-ink hover:bg-line`}>
          Skip (no profile)
        </button>
      </div>
      <p aria-live="polite" className="text-body">{saved}</p>
    </section>
  );
}

/** Short NON-DIAGNOSTIC screening: intro + disclaimer, 11 plates one at a time, result + disclaimer. */
export default function Screening() {
  const [test, setTest] = useState<ScreeningStart | null>(null);
  const [answers, setAnswers] = useState<(number | null)[]>([]);
  const [result, setResult] = useState<ScreeningResult | null>(null);
  const [status, setStatus] = useState<"intro" | "loading" | "plates" | "scoring" | "done" | "error">("intro");
  const [error, setError] = useState("");
  const [profileMsg, setProfileMsg] = useState("");
  const plateHeading = useRef<HTMLHeadingElement>(null);
  const resultHeading = useRef<HTMLHeadingElement>(null);

  async function begin() {
    setStatus("loading");
    setError("");
    setResult(null);
    setAnswers([]);
    setProfileMsg("");
    try {
      setTest(await startScreening());
      setStatus("plates");
      setTimeout(() => plateHeading.current?.focus(), 0);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "The test could not be started.");
      setStatus("error");
    }
  }

  async function answer(value: number | null) {
    if (!test) return;
    const next = [...answers, value];
    setAnswers(next);
    if (next.length < test.plates.length) {
      setTimeout(() => plateHeading.current?.focus(), 0); // move focus to the next plate
      return;
    }
    setStatus("scoring");
    try {
      setResult(await scoreScreening(test.seed, next));
      setStatus("done");
      setTimeout(() => resultHeading.current?.focus(), 0);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "The answers could not be scored.");
      setStatus("error");
    }
  }

  function applyProfile(p: StoredProfile) {
    setProfile(p);
    setProfileMsg(`Profile set to ${PROFILE_LABELS[p]}. The clothing and chart pages will start with it.`);
  }

  const n = answers.length;

  return (
    <div className="flex flex-col gap-6">
      {(status === "intro" || status === "loading" || status === "error") && (
        <section aria-labelledby="sc-intro" className="flex flex-col gap-4 rounded-lg border border-line bg-white p-5 sm:p-6">
          <h2 id="sc-intro" className="text-xl font-bold tracking-tight text-ink">Before you start</h2>
          <Disclaimer />
          <ul className="list-disc pl-5 text-body">
            <li>11 dot plates, one at a time. For each, choose the number you see, or &ldquo;I can&apos;t see a number&rdquo;.</li>
            <li>Use full screen brightness, turn off night mode or blue-light filters, and look straight at the screen.</li>
            <li>The plates are made in your browser session and are never saved.</li>
            <li>This test needs to see the dot pictures, so it is not usable with a screen reader alone.</li>
          </ul>
          <button type="button" onClick={begin} disabled={status === "loading"}
            className={`${button} self-center bg-primary px-8 py-3 text-white hover:bg-primary-dark disabled:bg-line disabled:text-body`}>
            {status === "loading" ? "Preparing the plates…" : "Start the test"}
          </button>
          {status === "error" && (
            <p role="alert" className="rounded-lg border-2 border-error-line bg-error-bg p-3 font-medium text-error-fg">
              <span aria-hidden="true">✕ </span><strong>Error:</strong>{" "}{error}
            </p>
          )}
          <ProfileControls />
        </section>
      )}

      {(status === "plates" || status === "scoring") && test && n < test.plates.length && (
        <section aria-labelledby="sc-plate" className="flex flex-col items-center gap-4 rounded-lg border border-line bg-white p-5 sm:p-6">
          <h2 id="sc-plate" ref={plateHeading} tabIndex={-1} className="text-xl font-bold tracking-tight text-ink focus:outline-none">
            Plate {n + 1} of {test.plates.length}
          </h2>
          {/* eslint-disable-next-line @next/next/no-img-element -- in-memory data URL from the server */}
          <img src={test.plates[n].image} alt={`Screening plate ${n + 1} of ${test.plates.length}: dots forming a number`}
            width={360} height={360} className="h-auto w-full max-w-[360px] rounded-full" />
          <p className="text-body">Which number do you see?</p>
          <div role="group" aria-label="Your answer" className="grid w-full max-w-sm grid-cols-4 gap-2">
            {DIGITS.map((d) => (
              <button key={d} type="button" onClick={() => answer(d)}
                className={`${button} border border-control bg-white py-3 text-lg text-ink hover:bg-line`}>
                {d}
              </button>
            ))}
          </div>
          <button type="button" onClick={() => answer(null)}
            className={`${button} w-full max-w-sm border border-control bg-page py-3 text-ink hover:bg-line`}>
            I can&apos;t see a number
          </button>
          {/* Progress bar (wireframe W5): decorative, the heading already says "Plate N of 11". */}
          <div aria-hidden="true" className="h-3 w-full max-w-sm overflow-hidden rounded-sm border border-control bg-white">
            <div className="h-full bg-primary" style={{ width: `${((n + 1) / test.plates.length) * 100}%` }} />
          </div>
        </section>
      )}
      {status === "scoring" && <p role="status">Working out your result…</p>}

      {status === "done" && result && (
        <section aria-labelledby="sc-result" className="flex flex-col gap-4 rounded-lg border border-line bg-white p-5 sm:p-6">
          {/* Boxed result heading and sentence (wireframe W5). */}
          <div className="flex flex-col gap-2 rounded-md border-2 border-ink p-4 text-center">
            <h2 id="sc-result" ref={resultHeading} tabIndex={-1} className="text-xl font-bold tracking-tight text-ink focus:outline-none">
              Your screening result
            </h2>
            <p className="text-lg font-semibold text-ink">{result.text}</p>
          </div>
          <Disclaimer text={result.disclaimer} />
          <p className="text-sm text-body">
            Plates read correctly: control {result.correct.control}, protan {result.correct.protan}, deutan{" "}
            {result.correct.deutan}, tritan {result.correct.tritan}.
          </p>
          <div className="flex flex-col gap-2">
            <h3 className="font-semibold text-ink">Limits of this test</h3>
            <ul className="list-disc pl-5 text-body">{result.limits.map((l) => <li key={l}>{l}</li>)}</ul>
          </div>

          {result.outcome === "red_green" && (
            // No protan/deutan hint: the test cannot separate them (measured), so the user always chooses.
            <div role="group" aria-labelledby="sc-choose" className="flex flex-col gap-2">
              <p id="sc-choose" className="text-body">
                Use this as my profile: this test cannot tell protan and deutan apart, so please choose one.
              </p>
              <div className="grid gap-3 sm:grid-cols-2">
                <button type="button" onClick={() => applyProfile("protan")} className={`${button} bg-primary text-white hover:bg-primary-dark`}>
                  Use Protan (red-weak)
                </button>
                <button type="button" onClick={() => applyProfile("deutan")} className={`${button} bg-primary text-white hover:bg-primary-dark`}>
                  Use Deutan (green-weak)
                </button>
              </div>
            </div>
          )}
          <div className="grid gap-3 sm:grid-cols-2">
            {result.suggested_profile && (
              <button type="button" onClick={() => applyProfile(result.suggested_profile!)}
                className={`${button} bg-primary text-white hover:bg-primary-dark`}>
                Use this as my profile ({PROFILE_LABELS[result.suggested_profile]})
              </button>
            )}
            <button type="button" onClick={begin} className={`${button} border border-control bg-white text-ink hover:bg-line`}>
              Take the test again
            </button>
          </div>
          <p aria-live="polite" className="text-body">{profileMsg}</p>

          <SaveResultButton
            service="screening"
            data={{ outcome: result.outcome, text: result.text, suggested_profile: result.suggested_profile }}
            note="Want to keep this? Saving stores only the result sentence and the suggested profile, not your answers or the plates."
          />
          <ProfileControls />
        </section>
      )}
    </div>
  );
}
