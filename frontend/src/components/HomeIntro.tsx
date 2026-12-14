"use client";

import { useEffect, useRef } from "react";
import { LOGO_CIRCLES } from "./Logo";

// ---- Tuning constants (px) -------------------------------------------------------------------
const PIN_DISTANCE = 250; // scrolling while the circles and title stay still
const ANIMATION_DISTANCE = 800; // scrolling over which they come together and move into the header
const JOIN_SHARE = 0.55; // first 55% of the animation: circles slide together, title moves beside them
const CIRCLE_SIZE_PHONE = 48; // circle diameter at the start, phone
const CIRCLE_SIZE_DESKTOP = 88; // circle diameter at the start, 640 px and wider
const CIRCLE_GAP_PHONE = 16; // space between the separate circles at the start, phone
const CIRCLE_GAP_DESKTOP = 32; // space between the separate circles at the start, 640 px and wider
const JOINED_SCALE_MAX = 3; // the joined brand in mid-screen is at most 3x the header brand
const FADE_BAND = 48; // the moving brand fades out over this distance before the header's bottom edge
const HEADER_LOGO = 32; // header logo box (Logo.tsx viewBox and h-8)
const HEADER_GAP = 8; // header gap between logo and "CVD Assist" (gap-2)
const HEADER_FONT = 18; // header brand font size (text-lg)

// Order of the circles in the starting row: blue, light, orange, so blue and orange slide inwards and
// the light one drops into place. The DOM order stays as in the logo, so the light circle is on top.
const ROW_ORDER = [0, 2, 1];

const clamp = (x: number) => Math.min(Math.max(x, 0), 1);
const ease = (x: number) => (1 - Math.cos(Math.PI * x)) / 2; // gentle ease-in-out, no jumps
const mix = (a: number, b: number, t: number) => a + (b - a) * t;

/** Home page intro. Three separate circles with "CVD Assist" (the page's h1) centred below. On scroll
 *  they stay pinned, then the circles slide together into the logo, the title moves beside them, and
 *  the joined brand shrinks towards the header brand. The moving brand is behind the header and fades
 *  out before reaching it, so it never covers the navigation or the name form; the header brand fades
 *  in at the same time. Scrolling back reverses it. With reduced motion nothing moves. */
export default function HomeIntro() {
  const section = useRef<HTMLElement>(null);
  const slots = useRef<(HTMLDivElement | null)[]>([]); // untransformed circle places (start layout)
  const dots = useRef<(HTMLDivElement | null)[]>([]); // the moving circles
  const titleSlot = useRef<HTMLDivElement>(null); // untransformed title place
  const title = useRef<HTMLHeadingElement>(null); // the moving title
  const fade = useRef<HTMLDivElement>(null); // tagline and scroll hint

  useEffect(() => {
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
    let frame = 0;

    function reset(brand: HTMLElement | null) {
      dots.current.forEach((d) => d && (d.style.transform = "", d.style.opacity = ""));
      if (title.current) title.current.style.transform = title.current.style.opacity = "";
      if (fade.current) fade.current.style.opacity = "";
      if (brand) brand.style.opacity = brand.style.pointerEvents = "";
    }

    function update() {
      frame = 0;
      const sec = section.current, ts = titleSlot.current, h1 = title.current, f = fade.current;
      const brand = document.getElementById("site-brand");
      const header = brand?.closest("header");
      const headerLogo = brand?.querySelector("svg");
      if (!sec || !ts || !h1 || !f || !brand || !header || !headerLogo) return;
      sec.style.setProperty("--intro-top", `${header.offsetHeight}px`); // pin just below the sticky header
      if (reduced.matches) return reset(brand);

      const p = clamp((window.scrollY - PIN_DISTANCE) / ANIMATION_DISTANCE);
      const a = ease(clamp(p / JOIN_SHARE)); // join phase
      const b = ease(clamp((p - JOIN_SHARE) / (1 - JOIN_SHARE))); // move-into-header phase

      // Start: the untransformed layout.
      const slotRects = slots.current.map((s) => s!.getBoundingClientRect());
      const t0 = ts.getBoundingClientRect();
      const startFont = parseFloat(getComputedStyle(h1).fontSize);
      const textW = (t0.width * HEADER_FONT) / startFont; // title width at header size
      const brandW = HEADER_LOGO + HEADER_GAP + textW; // header brand width

      // Middle: the joined brand, K x the header brand, centred where the circle row is.
      const k = Math.min(JOINED_SCALE_MAX, (window.innerWidth - 48) / brandW);
      // Centre of the row as shown on screen (the circles' screen order differs from the code order).
      const rowX = (Math.min(...slotRects.map((r) => r.left)) + Math.max(...slotRects.map((r) => r.right))) / 2;
      const rowY = (slotRects[0].top + slotRects[0].bottom) / 2;
      const midLeft = rowX - (k * brandW) / 2, midTop = rowY - (k * HEADER_LOGO) / 2;

      // End: the header brand.
      const L = headerLogo.getBoundingClientRect();
      const s = L.width / HEADER_LOGO;

      let groupTop = Infinity;
      LOGO_CIRCLES.forEach((c, i) => {
        const r = slotRects[i], d = dots.current[i]!;
        const size = r.width;
        const x0 = r.left + size / 2, y0 = r.top + size / 2;
        const x1 = midLeft + k * c.cx, y1 = midTop + k * c.cy, d1 = k * 2 * c.r;
        const x2 = L.left + s * c.cx, y2 = L.top + s * c.cy, d2 = s * 2 * c.r;
        const x = mix(mix(x0, x1, a), x2, b), y = mix(mix(y0, y1, a), y2, b), dd = mix(mix(size, d1, a), d2, b);
        d.style.transform = `translate(${x - x0}px, ${y - y0}px) scale(${dd / size})`;
        groupTop = Math.min(groupTop, y - dd / 2);
      });

      const tx1 = midLeft + k * (HEADER_LOGO + HEADER_GAP), ty1 = midTop, sc1 = (k * HEADER_FONT) / startFont;
      const tx2 = L.right + s * HEADER_GAP, ty2 = L.top, sc2 = (s * HEADER_FONT) / startFont;
      const tx = mix(mix(t0.left, tx1, a), tx2, b), ty = mix(mix(t0.top, ty1, a), ty2, b);
      h1.style.transform = `translate(${tx - t0.left}px, ${ty - t0.top}px) scale(${mix(mix(1, sc1, a), sc2, b)})`;
      groupTop = Math.min(groupTop, ty);

      // Fade out before the header edge (never over the links or form); the header brand fades in.
      const visible = clamp((groupTop - header.getBoundingClientRect().bottom) / FADE_BAND);
      dots.current.forEach((d) => d && (d.style.opacity = String(visible)));
      h1.style.opacity = String(visible);
      brand.style.opacity = String(1 - visible);
      brand.style.pointerEvents = visible > 0.5 ? "none" : ""; // a mostly faded brand never takes clicks
      f.style.opacity = String(1 - clamp(window.scrollY / (PIN_DISTANCE + ANIMATION_DISTANCE * 0.3)));
    }
    const schedule = () => {
      if (!frame) frame = requestAnimationFrame(update);
    };

    update();
    window.addEventListener("scroll", schedule, { passive: true });
    window.addEventListener("resize", schedule);
    reduced.addEventListener("change", schedule);
    return () => {
      cancelAnimationFrame(frame);
      window.removeEventListener("scroll", schedule);
      window.removeEventListener("resize", schedule);
      reduced.removeEventListener("change", schedule);
      reset(document.getElementById("site-brand")); // other pages: normal header brand
    };
  }, []);

  // Circle sizes and gaps come from the constants above (phone first, then 640 px and wider).
  const sizes = `.intro-row{--circle:${CIRCLE_SIZE_PHONE}px;--gap:${CIRCLE_GAP_PHONE}px}` +
    `@media (min-width:640px){.intro-row{--circle:${CIRCLE_SIZE_DESKTOP}px;--gap:${CIRCLE_GAP_DESKTOP}px}}`;

  return (
    // Tall section (visible height + scroll distance) so the inner part can stay pinned while it animates.
    <section ref={section} aria-labelledby="intro-title"
      style={{ "--intro-scroll": `${PIN_DISTANCE + ANIMATION_DISTANCE}px` } as React.CSSProperties}
      className="border-b border-line bg-white text-ink [--intro-top:0px] motion-safe:h-[calc(100svh-var(--intro-top)+var(--intro-scroll))]">
      <style>{sizes}</style>
      {/* Behind the sticky header (no z-index here), so nothing moving can cover the header. */}
      <div className="pointer-events-none flex flex-col items-center justify-center gap-6 px-4 py-20 text-center motion-safe:sticky motion-safe:top-[var(--intro-top)] motion-safe:h-[calc(100svh-var(--intro-top))] motion-safe:py-0">
        <div aria-hidden="true" className="intro-row flex items-center" style={{ gap: "var(--gap)" }}>
          {LOGO_CIRCLES.map((c, i) => (
            <div key={c.fill} ref={(el) => { slots.current[i] = el; }} style={{ order: ROW_ORDER.indexOf(i) }}
              className="h-[var(--circle)] w-[var(--circle)]">
              <div ref={(el) => { dots.current[i] = el; }} className="h-full w-full will-change-transform">
                {/* Colour opacity as in the logo, kept separate from the fade opacity set on scroll. */}
                <div className="h-full w-full rounded-full" style={{ backgroundColor: c.fill, opacity: c.opacity }} />
              </div>
            </div>
          ))}
        </div>
        <div ref={titleSlot} className="inline-flex">
          <h1 ref={title} id="intro-title"
            className="origin-top-left text-[40px] font-bold leading-[1.7778] tracking-tight will-change-transform sm:text-[64px]">
            CVD Assist
          </h1>
        </div>
        <div ref={fade} className="flex flex-col items-center gap-8">
          <p className="max-w-xl text-xl text-body sm:text-2xl">Everyday colour help for colour vision deficiency</p>
          <p className="text-sm text-muted motion-reduce:hidden">
            Scroll to explore <span aria-hidden="true">↓</span>
          </p>
        </div>
      </div>
    </section>
  );
}
