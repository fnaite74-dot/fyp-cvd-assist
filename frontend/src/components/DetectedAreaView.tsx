"use client";

import { useEffect, useRef } from "react";

type Props = {
  image: HTMLImageElement;
  width: number;
  height: number;
  maskPng: string; // white = garment, black = ignored background
  garmentShare: number; // 0..1
  segmentation: "grabcut" | "whole_image" | "failed_used_whole_image";
};

/**
 * Shows the photo with the ignored background darkened, so the user can check what was detected.
 * The meaning is also given in text (WCAG 1.4.1): a caption states what is highlighted and how much.
 */
export default function DetectedAreaView({ image, width, height, maskPng, garmentShare, segmentation }: Props) {
  const canvasRef = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    const ctx = canvas?.getContext("2d");
    if (!canvas || !ctx) return;
    let cancelled = false;
    const mask = new Image();
    mask.onload = () => {
      if (cancelled) return;
      ctx.clearRect(0, 0, width, height);
      ctx.drawImage(image, 0, 0, width, height);
      if (segmentation !== "grabcut") return; // whole image used: nothing to darken

      // Shade layer: dark everywhere, then cut out the garment using the mask as transparency.
      const m = document.createElement("canvas");
      m.width = mask.width;
      m.height = mask.height;
      const mctx = m.getContext("2d");
      if (!mctx) return;
      mctx.drawImage(mask, 0, 0);
      const px = mctx.getImageData(0, 0, m.width, m.height);
      for (let i = 0; i < px.data.length; i += 4) {
        px.data[i + 3] = px.data[i]; // white (garment) -> opaque, black (background) -> transparent
      }
      mctx.putImageData(px, 0, 0);

      const shade = document.createElement("canvas");
      shade.width = width;
      shade.height = height;
      const sctx = shade.getContext("2d");
      if (!sctx) return;
      sctx.fillStyle = "rgba(0, 0, 0, 0.65)";
      sctx.fillRect(0, 0, width, height);
      sctx.globalCompositeOperation = "destination-out"; // remove the shade where the garment is
      sctx.drawImage(m, 0, 0, width, height);
      ctx.drawImage(shade, 0, 0);
    };
    mask.src = maskPng;
    return () => {
      cancelled = true;
    };
  }, [image, width, height, maskPng, segmentation]);

  const caption =
    segmentation === "grabcut"
      ? `Detected garment: the bright area, about ${Math.round(garmentShare * 100)}% of the photo. The darkened area was ignored.`
      : segmentation === "whole_image"
        ? "You chose to use the whole photo, so nothing was ignored."
        : "The garment could not be detected, so the whole photo was used.";

  return (
    <figure className="flex flex-col gap-2">
      <canvas
        ref={canvasRef}
        width={width}
        height={height}
        role="img"
        aria-label={caption}
        className="block h-auto max-h-[420px] w-auto max-w-full self-start rounded-md border border-control"
      />
      <figcaption className="text-sm text-body">{caption}</figcaption>
    </figure>
  );
}
