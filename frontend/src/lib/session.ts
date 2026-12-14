// Anonymous session ID for saved results. No account, name or email.
// The server creates a random UUID4; the browser keeps it in localStorage.
// It is created only when the user first saves a result (opt-in), never just by visiting.

import { API_BASE_URL } from "./api";

const KEY = "cvd-assist-session-id";

export function storedSessionId(): string | null {
  try {
    return localStorage.getItem(KEY);
  } catch {
    return null; // storage blocked (e.g. private mode settings)
  }
}

export function forgetSessionId(): void {
  try {
    localStorage.removeItem(KEY);
  } catch {
    /* nothing to do */
  }
}

/** The stored ID, or a new one from the server (used only when saving). */
export async function ensureSessionId(): Promise<string> {
  const existing = storedSessionId();
  if (existing) return existing;
  const res = await fetch(`${API_BASE_URL}/api/session`, { method: "POST" });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  const id = ((await res.json()) as { session_id: string }).session_id;
  try {
    localStorage.setItem(KEY, id);
  } catch {
    /* the result is still saved, but cannot be found again after closing the page */
  }
  return id;
}
