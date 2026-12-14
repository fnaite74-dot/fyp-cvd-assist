// The user's colour vision profile, kept only in this browser (localStorage).
// Set by "Use this as my profile" after screening, set manually, or skipped ("none").
// It only chooses starting values on the clothing and chart pages; the user can always change them.

import { useSyncExternalStore } from "react";

export type StoredProfile = "none" | "protan" | "deutan" | "tritan";

/** Labels used wherever the profile is chosen (screening page and header), so the wording is the same. */
export const PROFILE_LABELS: Record<StoredProfile, string> = {
  none: "None (no profile)", protan: "Protan (red-weak)", deutan: "Deutan (green-weak)", tritan: "Tritan (blue-weak)",
};

const KEY = "cvd-assist-profile";
const EVENT = "cvd-assist-profile-change";
const VALID = new Set<StoredProfile>(["none", "protan", "deutan", "tritan"]);

export function getProfile(): StoredProfile | null {
  try {
    const v = localStorage.getItem(KEY);
    return v && VALID.has(v as StoredProfile) ? (v as StoredProfile) : null;
  } catch {
    return null;
  }
}

export function setProfile(p: StoredProfile): void {
  try {
    localStorage.setItem(KEY, p);
  } catch {
    /* storage blocked: the profile simply is not remembered */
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

/** The stored profile (null if never set). On the server it is always null. */
export function useStoredProfile(): StoredProfile | null {
  return useSyncExternalStore(subscribe, getProfile, () => null);
}
