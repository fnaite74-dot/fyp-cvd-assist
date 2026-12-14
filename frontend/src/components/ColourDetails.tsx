import type { ColourDescription } from "@/lib/api";
import CopyButton from "./CopyButton";

type Props = {
  colour: ColourDescription;
  percentage?: number; // only for dominant colours
  headingLevel?: "h3" | "h4";
};

/**
 * One colour, described fully in text. The swatch is decorative (aria-hidden):
 * name, family, HEX, RGB, percentage and explanation are all written out, so nothing
 * depends on seeing the colour (WCAG 1.4.1).
 */
export default function ColourDetails({ colour, percentage, headingLevel: H = "h3" }: Props) {
  const rgbText = `rgb(${colour.rgb.join(", ")})`;
  return (
    <div className="flex gap-4">
      {/* Dark + light double border keeps the swatch edge visible on any colour, even white. */}
      <div
        aria-hidden="true"
        className="h-16 w-16 shrink-0 rounded-md border-2 border-body shadow-[inset_0_0_0_2px_#fff]"
        style={{ backgroundColor: colour.hex }}
      />
      <div className="flex min-w-0 flex-col gap-1">
        <H className="text-lg font-semibold capitalize text-ink">{colour.name}</H>
        <p className="text-sm text-body">
          Family: <strong>a shade of {colour.family}</strong>
        </p>
        <dl className="grid grid-cols-[auto_1fr] items-center gap-x-3 gap-y-1 text-sm text-body">
          <dt className="font-medium">HEX</dt>
          <dd className="flex items-center gap-2">
            <code className="font-mono">{colour.hex}</code>
            <CopyButton text={colour.hex} label={`Copy HEX code ${colour.hex}`} />
          </dd>
          <dt className="font-medium">RGB</dt>
          <dd className="flex items-center gap-2">
            <code className="font-mono">{colour.rgb.join(", ")}</code>
            <CopyButton text={rgbText} label={`Copy RGB value ${rgbText}`} />
          </dd>
          {percentage !== undefined && (
            <>
              <dt className="font-medium">Share</dt>
              <dd className="flex items-center gap-2">
                <span className="font-semibold">{percentage}%</span>
                {/* The bar only repeats the number visually; it uses a neutral colour. */}
                <span aria-hidden="true" className="h-2 w-28 overflow-hidden rounded bg-line">
                  <span className="block h-full bg-body" style={{ width: `${percentage}%` }} />
                </span>
              </dd>
            </>
          )}
        </dl>
        <p className="text-sm text-muted">{colour.explanation}</p>
      </div>
    </div>
  );
}
