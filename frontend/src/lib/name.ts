// Optional welcome name, kept ONLY in this browser (localStorage). It is never sent to the server,
// never saved in the database and never added to a saved result. No account system (IR).

import { useSyncExternalStore } from "react";

export const NAME_MAX = 30;
const KEY = "cvd-assist-name";
const EVENT = "cvd-assist-name-change";

/** null = never asked (first visit); "" = skipped; otherwise the name (at most 30 characters). */
export function getName(): string | null {
  try {
    const v = localStorage.getItem(KEY);
    return v === null ? null : v.slice(0, NAME_MAX);
  } catch {
    return null;
  }
}

/** Save a name ("" = skip). Trimmed and cut to 30 characters. */
export function setName(name: string): void {
  try {
    localStorage.setItem(KEY, name.trim().slice(0, NAME_MAX));
  } catch {
    /* storage blocked: the name simply is not remembered */
  }
  window.dispatchEvent(new Event(EVENT)); // update open components in this tab
}

function subscribe(onChange: () => void): () => void {
  window.addEventListener(EVENT, onChange);
  window.addEventListener("storage", onChange); // other tabs
  return () => {
    window.removeEventListener(EVENT, onChange);
    window.removeEventListener("storage", onChange);
  };
}

/** The stored name; undefined on the server (not known yet), so nothing flashes before the browser reads it. */
export function useStoredName(): string | null | undefined {
  return useSyncExternalStore<string | null | undefined>(subscribe, getName, () => undefined);
}
