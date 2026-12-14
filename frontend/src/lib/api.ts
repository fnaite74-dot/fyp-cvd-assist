// Small helper for talking to the FastAPI backend.
// The URL can be changed with NEXT_PUBLIC_API_URL in frontend/.env.local.

export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export type HealthResponse = {
  status: "ok" | "degraded";
  version: string;
  database: "ok" | "unavailable";
};

export async function getHealth(timeoutMs = 5000): Promise<HealthResponse> {
  // Abort if the backend does not answer quickly, so the UI never hangs on "Checking".
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const res = await fetch(`${API_BASE_URL}/api/health`, {
      signal: controller.signal,
      cache: "no-store",
    });
    if (!res.ok) throw new Error(`Health check failed: HTTP ${res.status}`);
    return (await res.json()) as HealthResponse;
  } finally {
    clearTimeout(timer);
  }
}

// ---------- Colour identification ----------

export type ColourDescription = {
  name: string;
  family: string;
  hex: string;
  rgb: [number, number, number];
  explanation: string;
  delta_e: number;
};

export type DominantColour = ColourDescription & { percentage: number };

export type AnalyzeResponse = {
  colours: DominantColour[];
  other_percentage: number;
  pixels_analysed: number;
  image: { width: number; height: number };
  timing_ms: { read: number; decode: number; extract: number; total: number };
};

/** An error with a message that is safe to show to the user (status = HTTP status, if any). */
export class ApiError extends Error {
  constructor(message: string, public status?: number) {
    super(message);
  }
}

const OFFLINE =
  "The analysis server could not be reached. Check that the backend is running, then try again.";

// Plain-language fallbacks in case the server reply has no readable message.
const STATUS_MESSAGES: Record<number, string> = {
  400: "The image could not be read. It may be damaged or incomplete.",
  413: "The image is too large. Please choose a file under 10 MB.",
  415: "This file is not a supported image. Please choose a JPG, PNG or WEBP file.",
  422: "The request was not valid.",
};

async function postToApi<T>(path: string, init: RequestInit, timeoutMs: number): Promise<T> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  let res: Response;
  try {
    res = await fetch(`${API_BASE_URL}${path}`, { method: "POST", signal: controller.signal, ...init });
  } catch (err) {
    // fetch only throws for network problems (server down, CORS, timeout), never for HTTP errors.
    if (err instanceof DOMException && err.name === "AbortError") {
      throw new ApiError("The analysis took too long. Please try again or use a smaller image.");
    }
    throw new ApiError(OFFLINE);
  } finally {
    clearTimeout(timer);
  }
  if (!res.ok) {
    let detail: unknown;
    try {
      detail = (await res.json()).detail;
    } catch {
      /* reply was not JSON */
    }
    throw new ApiError(
      typeof detail === "string" ? detail : STATUS_MESSAGES[res.status] ?? "Something went wrong on the server. Please try again.",
      res.status,
    );
  }
  return (await res.json()) as T;
}

/** Send the image bytes as the request body (not a form), matching the backend. */
export function analyzeImage(image: Blob): Promise<AnalyzeResponse> {
  return postToApi<AnalyzeResponse>(
    "/api/color-id/analyze",
    { body: image, headers: { "Content-Type": image.type || "application/octet-stream" } },
    30000,
  );
}

// ---------- Clothing matching ----------

export type Profile = "none" | "protan" | "deutan" | "tritan";

export type Suggestion = {
  name: string;
  family: string;
  hex: string;
  rgb: [number, number, number];
  rule: string;
  reason: string;
  warning: string | null;
};

export type ClothingResponse = {
  garment_colour: DominantColour | null;
  garment_colours: DominantColour[];
  segmentation: "grabcut" | "whole_image" | "failed_used_whole_image";
  garment_share: number;
  mask_png: string; // data URL; white = detected garment
  suggestions: Suggestion[];
  profile: Profile;
  image: { width: number; height: number };
  timing_ms: { read: number; decode: number; analyse: number; total: number };
};

/** Send the photo bytes as the body; profile and the whole-image option go in the URL. */
export function analyzeClothing(image: Blob, profile: Profile, useWholeImage: boolean): Promise<ClothingResponse> {
  const params = new URLSearchParams({ profile, use_whole_image: String(useWholeImage) });
  return postToApi<ClothingResponse>(
    `/api/clothing/analyze?${params}`,
    { body: image, headers: { "Content-Type": image.type || "application/octet-stream" } },
    30000,
  );
}

// ---------- Map and chart check ----------

export type CvdType = "protan" | "deutan" | "tritan";

export type ChartColour = { name: string; family: string; hex: string; rgb: [number, number, number]; percentage: number };

export type ChartPair = {
  a: { name: string; family: string; hex: string; rgb: [number, number, number] };
  b: { name: string; family: string; hex: string; rgb: [number, number, number] };
  original_de00: number;
  simulated_de00: Record<CvdType, number>;
  flagged_for: CvdType[];
};

export type ChartResponse = {
  colours: ChartColour[];
  pairs: ChartPair[];
  suggestions: string[];
  message: string | null;
  palette_method: "exact" | "approximate_gradient";
  simulated_png: string; // data URL
  profile: CvdType;
  image: { width: number; height: number };
  timing_ms: { read: number; decode: number; analyse: number; total: number };
};

/** Send the chart image as the body; the profile chooses which simulated view comes back. */
export function analyzeChart(image: Blob, profile: CvdType): Promise<ChartResponse> {
  return postToApi<ChartResponse>(
    `/api/charts/analyze?${new URLSearchParams({ profile })}`,
    { body: image, headers: { "Content-Type": image.type || "application/octet-stream" } },
    30000,
  );
}

// ---------- Saved results (dashboard) ----------

export type ServiceName = "color_id" | "clothing" | "chart_check" | "screening";

// ---------- Screening (non-diagnostic) ----------

export type ScreeningStart = {
  seed: number;
  plates: { index: number; image: string }[]; // in-memory PNG data URLs; the digits are not sent
  disclaimer: string;
  limits: string[];
};

export type ScreeningOutcome = "inconclusive" | "mixed" | "no_tendency" | "blue_yellow" | "red_green";

export type ScreeningResult = {
  outcome: ScreeningOutcome;
  text: string;
  suggested_profile: "none" | "tritan" | null; // red-green: none suggested, the user chooses
  correct: Record<"control" | "protan" | "deutan" | "tritan", string>;
  disclaimer: string;
  limits: string[];
};

export function startScreening(): Promise<ScreeningStart> {
  return postToApi<ScreeningStart>("/api/screening/start", {}, 20000);
}

/** answers: one per plate, a digit 2-9 or null for "I can't see a number". */
export function scoreScreening(seed: number, answers: (number | null)[]): Promise<ScreeningResult> {
  return postToApi<ScreeningResult>(
    "/api/screening/score",
    { body: JSON.stringify({ seed, answers }), headers: { "Content-Type": "application/json" } },
    10000,
  );
}

export type SavedResult = {
  id: number;
  service: ServiceName;
  created_at: string;
  data: Record<string, unknown>;
};

function withSession(sessionId: string, init: RequestInit = {}): RequestInit {
  return { ...init, headers: { ...(init.headers ?? {}), "X-Session-Id": sessionId } };
}

/** Save one result. Only result data is sent (names, codes, numbers); never images. */
export function saveResult(sessionId: string, service: ServiceName, data: Record<string, unknown>): Promise<SavedResult> {
  return postToApi<SavedResult>(
    "/api/results",
    withSession(sessionId, { body: JSON.stringify({ service, data }), headers: { "Content-Type": "application/json" } }),
    10000,
  );
}

export function listResults(sessionId: string): Promise<SavedResult[]> {
  return postToApi<SavedResult[]>("/api/results", withSession(sessionId, { method: "GET" }), 10000);
}

export async function deleteResult(sessionId: string, id: number): Promise<void> {
  // 204 has no body, so this does not use postToApi's JSON parsing.
  let res: Response;
  try {
    res = await fetch(`${API_BASE_URL}/api/results/${id}`, withSession(sessionId, { method: "DELETE" }));
  } catch {
    throw new ApiError(OFFLINE);
  }
  if (!res.ok && res.status !== 404) throw new ApiError("The result could not be deleted. Please try again.");
}

export function deleteAllResults(sessionId: string): Promise<{ deleted: number }> {
  return postToApi<{ deleted: number }>("/api/results", withSession(sessionId, { method: "DELETE" }), 10000);
}

/** Name one colour (click-on-image picking). Only three numbers are sent, never the image. */
export function nameColour(rgb: [number, number, number]): Promise<ColourDescription> {
  const [r, g, b] = rgb;
  return postToApi<ColourDescription>(
    "/api/color-id/name",
    { body: JSON.stringify({ r, g, b }), headers: { "Content-Type": "application/json" } },
    10000,
  );
}
