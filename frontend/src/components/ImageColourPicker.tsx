"use client";

import { useEffect, useId, useRef, useState } from "react";
import { ApiError, nameColour, type ColourDescription } from "@/lib/api";
import ColourDetails from "./ColourDetails";

type Props = { image: HTMLImageElement; width: number; height: number };
type Point = { x: number; y: number };

const SAMPLE = 5; // average a 5x5 area so one noisy pixel does not decide the colour

/**
 * Click on the image (or use the keyboard) to identify the colour at that point.
 * Keyboard: Tab to the image, arrow keys move the crosshair (Shift = bigger steps),
 * Enter or Space identifies the colour.
 */
export default function ImageColourPicker({ image, width, height }: Props) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const helpId = useId();
  const [point, setPoint] = useState<Point | null>(null);
  const [picked, setPicked] = useState<ColourDescription | null>(null);
  const [status, setStatus] = useState<"idle" | "loading" | "error">("idle");
  const [message, setMessage] = useState("");

  // Draw the image at the same size that is sent for analysis.
  useEffect(() => {
    const ctx = canvasRef.current?.getContext("2d", { willReadFrequently: true });
    if (!ctx) return;
    ctx.clearRect(0, 0, width, height);
    ctx.drawImage(image, 0, 0, width, height);
  }, [image, width, height]);

  async function pickAt(p: Point) {
    const ctx = canvasRef.current?.getContext("2d", { willReadFrequently: true });
    if (!ctx) return;
    const half = Math.floor(SAMPLE / 2);
    const x0 = Math.max(0, p.x - half);
    const y0 = Math.max(0, p.y - half);
    const w = Math.min(width, p.x + half + 1) - x0;
    const h = Math.min(height, p.y + half + 1) - y0;
    const data = ctx.getImageData(x0, y0, w, h).data;

    // Average only visible pixels (alpha >= 50%), the same rule the server uses.
    const sum = [0, 0, 0];
    let n = 0;
    for (let i = 0; i < data.length; i += 4) {
      if (data[i + 3] < 128) continue;
      sum[0] += data[i];
      sum[1] += data[i + 1];
      sum[2] += data[i + 2];
      n++;
    }
    if (n === 0) {
      setPicked(null);
      setStatus("error");
      setMessage("This part of the image is transparent, so it has no colour.");
      return;
    }
    const rgb = sum.map((v) => Math.round(v / n)) as [number, number, number];
    setStatus("loading");
    setMessage("Identifying the colour…");
    try {
      setPicked(await nameColour(rgb));
      setStatus("idle");
      setMessage("");
    } catch (err) {
      setStatus("error");
      setMessage(err instanceof ApiError ? err.message : "The colour could not be identified.");
    }
  }

  function handleClick(e: React.MouseEvent<HTMLCanvasElement>) {
    // The canvas is shown smaller than its real size, so scale the click position.
    const rect = e.currentTarget.getBoundingClientRect();
    const p = {
      x: Math.min(width - 1, Math.max(0, Math.floor(((e.clientX - rect.left) / rect.width) * width))),
      y: Math.min(height - 1, Math.max(0, Math.floor(((e.clientY - rect.top) / rect.height) * height))),
    };
    setPoint(p);
    pickAt(p);
  }

  function handleKey(e: React.KeyboardEvent<HTMLDivElement>) {
    const current = point ?? { x: Math.floor(width / 2), y: Math.floor(height / 2) };
    const step = Math.max(1, Math.round((e.shiftKey ? 0.1 : 0.02) * Math.max(width, height)));
    const moves: Record<string, Point> = {
      ArrowLeft: { x: current.x - step, y: current.y },
      ArrowRight: { x: current.x + step, y: current.y },
      ArrowUp: { x: current.x, y: current.y - step },
      ArrowDown: { x: current.x, y: current.y + step },
    };
    if (e.key in moves) {
      e.preventDefault(); // stop the page from scrolling
      const m = moves[e.key];
      setPoint({ x: Math.min(width - 1, Math.max(0, m.x)), y: Math.min(height - 1, Math.max(0, m.y)) });
    } else if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      setPoint(current);
      pickAt(current);
    }
  }

  return (
    <div className="flex flex-col gap-3">
      <p id={helpId} className="text-sm text-body">
        Click anywhere on the image to identify that colour. With a keyboard: press Tab to select
        the image, move the crosshair with the arrow keys (hold Shift for bigger steps), then
        press Enter.
      </p>
      <div
        tabIndex={0}
        role="group"
        aria-label="Image colour picker"
        aria-describedby={helpId}
        onKeyDown={handleKey}
        onFocus={() => setPoint((p) => p ?? { x: Math.floor(width / 2), y: Math.floor(height / 2) })}
        className="relative self-start rounded-lg focus-visible:outline focus-visible:outline-3 focus-visible:outline-offset-4 focus-visible:outline-brand"
      >
        <canvas
          ref={canvasRef}
          width={width}
          height={height}
          onClick={handleClick}
          className="block h-auto max-h-[480px] w-auto max-w-full cursor-crosshair rounded-md border border-control bg-page"
        />
        {point && (
          // Black and white rings: visible on any colour.
          <span
            aria-hidden="true"
            className="pointer-events-none absolute h-6 w-6 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-white shadow-[0_0_0_2px_#000,inset_0_0_0_2px_#000]"
            style={{ left: `${((point.x + 0.5) / width) * 100}%`, top: `${((point.y + 0.5) / height) * 100}%` }}
          />
        )}
      </div>

      <div aria-live="polite" className="min-h-6">
        {status === "loading" && <p role="status" className="text-body">{message}</p>}
        {status === "error" && (
          <p role="alert" className="rounded-lg border-2 border-error-line bg-error-bg p-3 font-medium text-error-fg">
            <span aria-hidden="true">✕ </span><strong>Error:</strong>{" "}
            {message}
          </p>
        )}
        {status === "idle" && picked && (
          <div className="rounded-md border border-control bg-white p-4">
            <p className="mb-3 text-sm font-semibold text-ink">Colour at the selected point:</p>
            <ColourDetails colour={picked} headingLevel="h4" />
          </div>
        )}
      </div>
    </div>
  );
}
