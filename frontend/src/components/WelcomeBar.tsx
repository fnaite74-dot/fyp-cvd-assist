"use client";

import Link from "next/link";
import { useId, useRef, useState } from "react";
import { NAME_MAX, setName, useStoredName } from "@/lib/name";
import { PROFILE_LABELS, setProfile, useStoredProfile, type StoredProfile } from "@/lib/profile";

const PROFILE_TEXT: Record<StoredProfile, string> = { none: "none", protan: "Protan", deutan: "Deutan", tritan: "Tritan" };
// Light header and white panel: blue focus ring (5.2:1 on white).
const focus = "focus-visible:outline focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-brand";
const button = `min-h-9 rounded-md border px-3 py-1 text-sm font-semibold motion-safe:transition-colors ${focus}`;
const focusLight = "focus-visible:outline focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-brand";

/** "Profile: ... · Set" button with a small disclosure panel to set the profile (same wording as the
 *  screening page). Opens and closes with the button or Esc; focus moves into the panel and back. */
function ProfileQuick({ firstVisit }: { firstVisit: boolean }) {
  const profile = useStoredProfile();
  const [open, setOpen] = useState(false);
  const [choice, setChoice] = useState<StoredProfile | "">("");
  const toggle = useRef<HTMLButtonElement>(null);
  const select = useRef<HTMLSelectElement>(null);
  const panelId = useId();
  const selectId = useId();

  function show() {
    setChoice(profile ?? ""); // nothing preselected unless a profile is already set
    setOpen(true);
    setTimeout(() => select.current?.focus(), 0);
  }
  function hide() {
    setOpen(false);
    toggle.current?.focus();
  }

  return (
    <div onKeyDown={(e) => { if (e.key === "Escape" && open) { e.stopPropagation(); hide(); } }}>
      <button ref={toggle} type="button" aria-expanded={open} aria-controls={panelId}
        onClick={() => (open ? hide() : show())}
        className={`${button} min-w-36 border-control bg-white text-left text-ink hover:bg-page`}>
        {firstVisit ? "Set your profile" : <>Profile: {PROFILE_TEXT[profile ?? "none"]} <span aria-hidden="true">·</span> Set</>}
        <span aria-hidden="true"> {open ? "▴" : "▾"}</span>
      </button>
      {open && (
        // Positioned against the welcome area: full width on a phone, 22rem on the right on larger screens.
        <div id={panelId} data-panel-open="" role="group" aria-label="Colour vision profile"
          className="absolute left-0 right-0 top-full z-50 mt-2 flex flex-col gap-3 rounded-lg border border-control bg-white p-4 text-ink shadow-lg sm:left-auto sm:w-[22rem]">
          <p className="text-sm text-body">
            Your profile only sets the starting view on the clothing and chart pages. It is stored in this browser
            only. You can change it at any time.
          </p>
          <div className="flex flex-col gap-1">
            <label htmlFor={selectId} className="font-medium">Set my profile manually</label>
            <select ref={select} id={selectId} value={choice} onChange={(e) => setChoice(e.target.value as StoredProfile | "")}
              className={`min-h-10 rounded-md border border-control bg-white px-3 py-2 text-ink ${focusLight}`}>
              <option value="">Choose a profile...</option>
              {(Object.keys(PROFILE_LABELS) as StoredProfile[]).map((p) => <option key={p} value={p}>{PROFILE_LABELS[p]}</option>)}
            </select>
          </div>
          <button type="button" disabled={!choice}
            onClick={() => { if (!choice) return; setProfile(choice); hide(); }}
            className={`min-h-10 self-start rounded-md bg-primary px-4 py-2 font-semibold text-white hover:bg-primary-dark disabled:cursor-not-allowed disabled:bg-line disabled:text-body ${focusLight}`}>
            Set profile
          </button>
          <Link href="/screening" onClick={() => setOpen(false)}
            className={`text-sm font-semibold text-brand-dark underline underline-offset-2 ${focusLight}`}>
            Not sure? Take the optional screening test
          </Link>
        </div>
      )}
    </div>
  );
}

/** Welcome part of the site header. The name is shown as plain text and stays in this browser only.
 *  Links to saved results and the screening are in the main navigation. */
export default function WelcomeBar() {
  const name = useStoredName();
  const profile = useStoredProfile();
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState("");
  const welcome = useRef<HTMLParagraphElement>(null);
  const inputId = useId();

  function finish(value: string) {
    setName(value);
    setEditing(false);
    setTimeout(() => welcome.current?.focus(), 0); // keep keyboard focus in the bar after the form closes
  }

  if (name === undefined) return <div className="min-h-9" />; // not read yet

  return (
    <div className="relative flex w-full flex-wrap items-center gap-x-3 gap-y-2 py-1 text-sm text-ink sm:w-auto sm:justify-end">
      {name === null || editing ? (
        <form className="flex flex-wrap items-center gap-2"
          onSubmit={(e) => { e.preventDefault(); finish(draft); }}>
          <label htmlFor={inputId} className="font-medium">
            {name === null ? "Welcome! You can tell us your name (optional)" : "Your name (optional)"}
          </label>
          <input id={inputId} type="text" value={draft} maxLength={NAME_MAX} autoComplete="given-name"
            autoFocus={editing} onChange={(e) => setDraft(e.target.value.slice(0, NAME_MAX))}
            className={`min-h-9 w-40 rounded-md border border-control bg-white px-2 py-1 text-ink ${focus}`} />
          <button type="submit" className={`${button} border-primary bg-primary text-white hover:bg-primary-dark`}>Save</button>
          <button type="button" onClick={() => finish("")} className={`${button} border-control bg-white text-ink hover:bg-page`}>Skip</button>
        </form>
      ) : (
        <>
          <p ref={welcome} tabIndex={-1} className="font-semibold focus:outline-none">
            {name ? `Welcome, ${name}` : "Welcome!"}
          </p>
          <button type="button" onClick={() => { setDraft(name); setEditing(true); }}
            className={`${button} border-control bg-white text-ink hover:bg-page`}>
            Change name
          </button>
        </>
      )}
      <ProfileQuick firstVisit={name === null && profile === null} />
    </div>
  );
}
