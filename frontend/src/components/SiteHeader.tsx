"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import Logo from "./Logo";
import WelcomeBar from "./WelcomeBar";

const LINKS = [
  { href: "/", label: "Home" },
  { href: "/color-id", label: "Colour" },
  { href: "/clothing", label: "Clothing" },
  { href: "/chart-check", label: "Charts" },
  { href: "/screening", label: "Screening" },
  { href: "/dashboard", label: "My results" },
];

/** Site header on every page: brand, welcome (name and profile) and the main navigation.
 *  The current page is shown by bold text, an underline bar and aria-current, not by colour alone. */
export default function SiteHeader() {
  const path = usePathname();
  return (
    // Home page only: the header stays at the top so the big intro title can shrink into it.
    // While the profile panel is open the header is raised above the home intro.
    // Light header (wireframes W1-W6): brand on the left, name and profile on the right, the navigation in a
    // second row. One row does not fit: the optional name form alone is about 550 px wide.
    <header className={`z-30 border-b border-line bg-white text-ink has-[[data-panel-open]]:z-50 ${path === "/" ? "sticky top-0" : "relative"}`}>
      <div className="mx-auto flex w-full max-w-6xl flex-wrap items-center justify-between gap-x-6 gap-y-1 px-4 pt-2 sm:px-6">
        {/* One link to the home page (logo decorative). On the home page, HomeIntro fades it in as the big
            intro brand fades out; when it has focus it is always fully visible (!opacity-100 beats the
            inline fade).
            Order: right after the "Skip to main content" link. On the home page itself a click scrolls to the top instead of navigating. */}
        <Link id="site-brand" href="/" aria-label="CVD Assist, go to home page"
          onClick={(e) => {
            if (path !== "/") return;
            e.preventDefault();
            const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
            window.scrollTo({ top: 0, behavior: reduced ? "auto" : "smooth" });
          }}
          className="flex shrink-0 items-center gap-2 rounded-md text-lg font-bold leading-8 tracking-tight focus:opacity-100! focus-visible:outline focus-visible:outline-3 focus-visible:outline-offset-4 focus-visible:outline-brand">
          <Logo />
          CVD Assist
        </Link>
        {/* Keyboard order as before: brand, name and profile, navigation. */}
        <WelcomeBar />
        <nav aria-label="Main" className="-mx-1 w-full">
          {/* Links wrap onto extra lines on a phone, so no link is hidden. Thin dividers between links. */}
          <ul className="flex flex-wrap items-center gap-y-1 text-sm">
            {LINKS.map(({ href, label }, i) => {
              const current = href === "/" ? path === "/" : path.startsWith(href);
              return (
                <li key={href} className={i > 0 ? "border-l border-line" : ""}>
                  <Link
                    href={href}
                    aria-current={current ? "page" : undefined}
                    className={`mx-1 block rounded-sm border-b-2 px-2 py-2 focus-visible:outline focus-visible:outline-3 focus-visible:outline-offset-0 focus-visible:outline-brand motion-safe:transition-colors ${
                      current ? "border-ink font-bold text-ink" : "border-transparent text-body hover:border-control hover:text-ink"
                    }`}
                  >
                    {label}
                  </Link>
                </li>
              );
            })}
          </ul>
        </nav>
      </div>
    </header>
  );
}
