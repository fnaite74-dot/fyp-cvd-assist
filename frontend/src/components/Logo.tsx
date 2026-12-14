/** The three logo circles in a 32 x 32 box. Drawn in this order (the light one on top).
 *  Shared by the header logo and the home intro, which slides them together into this shape. */
export const LOGO_CIRCLES = [
  { cx: 12, cy: 13, r: 8, fill: "#0072B2", opacity: 1 }, // Okabe-Ito blue
  { cx: 20, cy: 13, r: 8, fill: "#E69F00", opacity: 0.9 }, // Okabe-Ito orange
  { cx: 16, cy: 20, r: 8, fill: "#56B4E9", opacity: 0.85 }, // Okabe-Ito sky blue (visible on the light header)
];

/** Simple logo: three overlapping circles (decorative; the brand name next to it is real text). */
export default function Logo({ className = "h-8 w-8" }: { className?: string }) {
  return (
    <svg aria-hidden="true" viewBox="0 0 32 32" className={`shrink-0 ${className}`}>
      {LOGO_CIRCLES.map((c) => (
        <circle key={c.fill} cx={c.cx} cy={c.cy} r={c.r} fill={c.fill} fillOpacity={c.opacity} />
      ))}
    </svg>
  );
}
