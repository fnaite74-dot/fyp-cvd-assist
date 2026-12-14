"use client";

import Link from "next/link";
import { useState } from "react";
import { ApiError, saveResult, type ServiceName } from "@/lib/api";
import { ensureSessionId, forgetSessionId } from "@/lib/session";

type Props = {
  service: ServiceName;
  /** Result data only (names, codes, numbers). Never images. */
  data: Record<string, unknown>;
  /** What saving stores, in plain words (defaults to the colour-result wording). */
  note?: string;
};

const DEFAULT_NOTE =
  "Want to keep this? Saving stores only the colour names, codes and numbers shown here. The image is never saved.";

/** Opt-in: nothing is stored unless the user clicks this button. */
export default function SaveResultButton({ service, data, note = DEFAULT_NOTE }: Props) {
  const [state, setState] = useState<"idle" | "saving" | "saved" | "error">("idle");
  const [message, setMessage] = useState("");

  async function save() {
    setState("saving");
    setMessage("");
    try {
      try {
        await saveResult(await ensureSessionId(), service, data);
      } catch (err) {
        // The stored session no longer exists on the server (e.g. database reset): start a new one once.
        if (!(err instanceof ApiError && err.status === 404)) throw err;
        forgetSessionId();
        await saveResult(await ensureSessionId(), service, data);
      }
      setState("saved");
    } catch (err) {
      setState("error");
      setMessage(err instanceof ApiError ? err.message : "The result could not be saved. Please try again.");
    }
  }

  return (
    <div className="flex flex-col gap-2 rounded-md border border-line bg-page p-4">
      <p className="text-sm text-body">{note}</p>
      <div className="flex flex-wrap items-center gap-3">
        <button
          type="button"
          onClick={save}
          disabled={state === "saving" || state === "saved"}
          className="rounded-md bg-primary px-5 py-2.5 font-semibold text-white hover:bg-primary-dark focus-visible:outline focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-brand disabled:cursor-not-allowed disabled:bg-line disabled:text-body"
        >
          {state === "saving" ? "Saving…" : state === "saved" ? "Saved ✓" : "Save this result to my dashboard"}
        </button>
        <span aria-live="polite">
          {state === "saved" && (
            <span className="inline-flex flex-wrap items-center gap-1 rounded-lg border-2 border-ok-line bg-ok-bg px-3 py-1 font-medium text-ok-fg">
              <span aria-hidden="true">✓</span> Saved.{" "}
              <Link href="/dashboard" className="font-medium text-brand-dark underline underline-offset-2">
                View my dashboard
              </Link>
            </span>
          )}
        </span>
      </div>
      {state === "error" && (
        <p role="alert" className="rounded-lg border-2 border-error-line bg-error-bg p-3 font-medium text-error-fg">
          <span aria-hidden="true">✕ </span><strong>Error:</strong>{" "}
          {message}
        </p>
      )}
    </div>
  );
}
