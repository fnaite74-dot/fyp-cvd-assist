import type { Suggestion } from "@/lib/api";
import CopyButton from "./CopyButton";

const RULE_LABELS: Record<string, string> = {
  complementary: "Complementary",
  analogous: "Analogous",
  triadic: "Triadic",
  "contrasting neutral": "Contrasting neutral",
  "tonal neutral": "Tonal neutral",
};

/**
 * One suggested colour, described fully in text. The two swatches (garment + suggestion) are a
 * decorative preview of the pair; everything they show is also written out.
 */
export default function SuggestionCard({ s, garmentHex }: { s: Suggestion; garmentHex: string }) {
  return (
    <div className="flex h-full flex-col gap-3">
      {/* Garment colour and suggestion side by side, full card width (decorative). */}
      <div aria-hidden="true" className="flex">
        <div className="h-14 flex-1 rounded-l-md border-2 border-r-0 border-body" style={{ backgroundColor: garmentHex }} />
        <div className="h-14 flex-1 rounded-r-md border-2 border-body" style={{ backgroundColor: s.hex }} />
      </div>
      <div className="flex min-w-0 flex-1 flex-col gap-1 text-sm">
        <p className="text-xs font-semibold uppercase tracking-wide text-muted">{RULE_LABELS[s.rule] ?? s.rule}</p>
        <h4 className="text-base font-semibold capitalize text-ink">{s.name}</h4>
        <p className="text-body">
          Family: <strong>a shade of {s.family}</strong>
        </p>
        <p className="flex flex-wrap items-center gap-2 text-body">
          <span className="font-medium">HEX</span> <code className="font-mono">{s.hex}</code>
          <CopyButton text={s.hex} label={`Copy HEX code ${s.hex}`} />
          <span className="font-medium">RGB</span> <code className="font-mono">{s.rgb.join(", ")}</code>
        </p>
        <p className="text-body">{s.reason}</p>
        {s.warning && (
          <p className="mt-auto rounded-md border-2 border-dashed border-notice-line bg-notice-bg p-2 font-medium text-notice-fg">
            <span aria-hidden="true">⚠ </span>
            <span className="sr-only">Warning: </span>
            {s.warning}
          </p>
        )}
      </div>
    </div>
  );
}
