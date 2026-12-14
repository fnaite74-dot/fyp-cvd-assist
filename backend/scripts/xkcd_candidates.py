"""List XKCD names that need a cleaning decision (Phase 1, Step 2).

Run from backend/:  .venv\\Scripts\\python -m scripts.xkcd_candidates

It only REPORTS candidates; it changes nothing. For each flagged name it shows the
nearest colour that is NOT flagged and the CIEDE2000 distance to it. A small distance
means the colour is still covered if we drop the name; a large one means we should
rename it so that part of colour space keeps a name.
"""

import re
from collections import Counter

import numpy as np

from app.services.color_id.ciede2000 import ciede2000
from app.services.color_id.color_space import srgb8_to_lab
from app.services.color_id.xkcd import hex_to_rgb, read_raw_xkcd

# Whole-word matches only (so "ass" would not match "grass").
KEYWORDS = {
    "crude": ["shit", "poo", "poop", "puke", "vomit", "barf", "booger", "snot", "diarrhea", "piss", "bile"],
    "judgemental": ["ugly", "nasty", "icky", "gross", "sick", "sickly", "boring", "weird", "bland"],
    "skin-tone": ["skin", "flesh", "nude", "nudes"],
}


def category(name: str) -> str | None:
    words = set(re.findall(r"[a-z]+", name.lower()))
    for cat, keys in KEYWORDS.items():
        if words & set(keys):
            return cat
    return None


def candidate_rows() -> list[dict]:
    """One row per flagged name, with its nearest unflagged colour (used to prefill the CSV)."""
    entries = read_raw_xkcd()
    keep = [(n, h) for n, h in entries if not category(n)]
    keep_lab = srgb8_to_lab(np.array([hex_to_rgb(h) for _, h in keep]))
    rows = []
    for name, h in entries:
        cat = category(name)
        if not cat:
            continue
        d = ciede2000(srgb8_to_lab(hex_to_rgb(h)), keep_lab)
        i = int(np.argmin(d))
        rows.append({"original_name": name, "hex": h, "category": cat,
                     "nearest_kept_name": keep[i][0], "nearest_kept_dE00": round(float(d[i]), 2)})
    return rows


def main() -> None:
    entries = read_raw_xkcd()
    print(f"raw entries: {len(entries)}")

    # Duplicate checks.
    name_dupes = [n for n, c in Counter(n for n, _ in entries).items() if c > 1]
    hex_dupes = [h for h, c in Counter(h for _, h in entries).items() if c > 1]
    print(f"duplicate names: {name_dupes or 'none'}")
    for h in hex_dupes:
        print(f"duplicate hex {h}: {[n for n, x in entries if x == h]}")
    if not hex_dupes:
        print("duplicate hex: none")

    flagged = [(n, h, category(n)) for n, h in entries if category(n)]
    keep = [(n, h) for n, h in entries if not category(n)]
    keep_lab = srgb8_to_lab(np.array([hex_to_rgb(h) for _, h in keep]))

    print(f"\nflagged: {len(flagged)} " + str(dict(Counter(c for *_, c in flagged))))
    print(f"{'category':<12} {'name':<20} {'hex':<8} {'nearest kept colour':<22} {'hex':<8} dE00")
    for cat in KEYWORDS:
        for name, h, c in flagged:
            if c != cat:
                continue
            d = ciede2000(srgb8_to_lab(hex_to_rgb(h)), keep_lab)
            i = int(np.argmin(d))
            print(f"{c:<12} {name:<20} {h:<8} {keep[i][0]:<22} {keep[i][1]:<8} {d[i]:.2f}")


if __name__ == "__main__":
    main()
