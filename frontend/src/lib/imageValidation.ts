// Upload rules: JPEG, PNG or WEBP only, at most 10 MB. Must match backend/app/config.py.

export const ALLOWED_TYPES = ["image/jpeg", "image/png", "image/webp"] as const;
export const ALLOWED_EXTENSIONS = [".jpg", ".jpeg", ".png", ".webp"] as const;
export const MAX_FILE_BYTES = 10 * 1024 * 1024; // 10 MB

export type ValidationResult = { ok: true } | { ok: false; message: string };

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export function validateImageFile(file: File): ValidationResult {
  const name = file.name.toLowerCase();
  const hasAllowedExtension = ALLOWED_EXTENSIONS.some((ext) => name.endsWith(ext));
  // Some browsers leave file.type empty, so the extension is checked as well.
  // This is a convenience check only; the backend must re-check the real file content.
  const hasAllowedType =
    (ALLOWED_TYPES as readonly string[]).includes(file.type) ||
    (file.type === "" && hasAllowedExtension);

  if (!hasAllowedType || !hasAllowedExtension) {
    return {
      ok: false,
      message: `"${file.name}" is not a supported image. Please choose a JPG, PNG or WEBP file.`,
    };
  }
  if (file.size === 0) {
    return { ok: false, message: `"${file.name}" is empty. Please choose another image.` };
  }
  if (file.size > MAX_FILE_BYTES) {
    return {
      ok: false,
      message: `"${file.name}" is ${formatBytes(file.size)}. The maximum size is ${formatBytes(MAX_FILE_BYTES)}.`,
    };
  }
  return { ok: true };
}
