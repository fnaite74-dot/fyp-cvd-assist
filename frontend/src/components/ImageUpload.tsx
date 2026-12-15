"use client";

import { useEffect, useId, useState } from "react";
import { ALLOWED_EXTENSIONS, formatBytes, MAX_FILE_BYTES, validateImageFile } from "@/lib/imageValidation";

type ImageUploadProps = {
  /** Called with a valid file; the parent decides what to do with it. */
  onFileSelected?: (file: File) => void;
  label?: string;
  /** Hide the image preview when the page shows the image itself (e.g. the colour picker). */
  showPreview?: boolean;
};

/**
 * Shared image picker used by every service.
 * - Privacy notice is shown BEFORE the user picks a file (images are never stored).
 * - Works with mouse, touch, drag-and-drop and keyboard (native file input).
 * - Preview uses a local object URL: the image stays in the browser's memory.
 */
export default function ImageUpload({ onFileSelected, label = "Choose an image", showPreview = true }: ImageUploadProps) {
  const inputId = useId();
  const noticeId = useId();
  const [file, setFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);

  // Free the preview memory when the image changes or the component is removed.
  useEffect(() => {
    return () => {
      if (previewUrl) URL.revokeObjectURL(previewUrl);
    };
  }, [previewUrl]);

  function handleFile(candidate: File | undefined) {
    if (!candidate) return;
    const result = validateImageFile(candidate);
    if (!result.ok) {
      setError(result.message);
      setFile(null);
      setPreviewUrl(null);
      return;
    }
    setError(null);
    setFile(candidate);
    setPreviewUrl(URL.createObjectURL(candidate));
    onFileSelected?.(candidate);
  }

  return (
    <div className="flex flex-col gap-4">
      <div id={noticeId} className="rounded-md border border-line bg-page p-3 text-sm text-body">
        <p className="font-semibold text-ink">
          <span aria-hidden="true">🔒 </span>Privacy notice
        </p>
        <p className="mt-1">
          Your image is analysed in memory and is never saved. Only the results (such as color
          names and codes) are kept, and only if you choose to save them. You can delete them at any
          time. Please avoid photos that show faces or personal information.
        </p>
      </div>

      <label
        htmlFor={inputId}
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          handleFile(e.dataTransfer.files[0]);
        }}
        className={`flex cursor-pointer flex-col items-center gap-2 rounded-md border-2 border-dashed px-4 py-8 text-center focus-within:outline focus-within:outline-3 focus-within:outline-offset-2 focus-within:outline-brand ${
          dragging ? "border-brand bg-brand-soft" : "border-control bg-white hover:bg-page"
        }`}
      >
        {/* Decorative upload arrow in a small box (wireframe). */}
        <span aria-hidden="true" className="flex h-9 w-9 items-center justify-center rounded-md border border-control bg-page text-lg font-bold text-ink">↑</span>
        <span className="text-lg font-semibold text-ink">{label}</span>
        <span className="text-sm text-body">
          Click, press Enter, or drag a file here. {ALLOWED_EXTENSIONS.join(", ").toUpperCase()} up to{" "}
          {formatBytes(MAX_FILE_BYTES)}.
        </span>
        {/* sr-only keeps the input focusable by keyboard while the label is the visible target. */}
        <input
          id={inputId}
          type="file"
          accept="image/jpeg,image/png,image/webp"
          aria-describedby={noticeId}
          className="sr-only"
          onChange={(e) => {
            handleFile(e.target.files?.[0]);
            e.target.value = ""; // allow re-selecting the same file after an error
          }}
        />
      </label>

      {/* role="alert" reads the error aloud immediately; the "✕" + the word "Error:" + text mean it is not colour-only. */}
      {error && (
        <p role="alert" className="rounded-lg border-2 border-error-line bg-error-bg p-3 font-medium text-error-fg">
          <span aria-hidden="true">✕ </span><strong>Error:</strong>{" "}
          {error}
        </p>
      )}

      {file && previewUrl && (
        <figure className="flex flex-col gap-2">
          {showPreview && (
            // eslint-disable-next-line @next/next/no-img-element -- local blob URL, next/image adds nothing here
            <img src={previewUrl} alt={`Preview of ${file.name}`} className="max-h-64 w-auto max-w-full self-start rounded-md border border-line" />
          )}
          <figcaption className="text-sm text-body">
            <span aria-hidden="true">✓ </span>
            {file.name} ({formatBytes(file.size)}) is ready.
          </figcaption>
        </figure>
      )}
    </div>
  );
}
