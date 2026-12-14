"""Build data/colors.json from the raw XKCD file + the approved cleaning decisions.

Run from backend/:  .venv\\Scripts\\python -m scripts.build_color_dataset

Steps:
1. Check the raw file is unchanged (SHA-256).
2. Apply every row of data/xkcd/cleaning_decisions.csv (drop or rename).
3. Add Lab values and a basic colour family to each colour.
4. Write data/colors.json and print a short report (family counts, borderline colours).
"""

import csv
import hashlib
import json

import numpy as np

from app.config import DATA_DIR
from app.services.color_id.color_space import srgb8_to_lab
from app.services.color_id.families import (
    BASIC_TERMS,
    assign_families,
    basic_word,
    family_examples,
    leave_one_out_agreement,
)
from app.services.color_id.xkcd import XKCD_RAW, XKCD_RAW_SHA256, hex_to_rgb, read_raw_xkcd

DECISIONS_CSV = DATA_DIR / "xkcd" / "cleaning_decisions.csv"
OUTPUT_JSON = DATA_DIR / "colors.json"


def load_decisions() -> dict[str, dict]:
    with open(DECISIONS_CSV, newline="", encoding="utf-8") as f:
        return {row["original_name"]: row for row in csv.DictReader(f)}


def build() -> list[dict]:
    """Return the cleaned colour list (pure function: reads files, writes nothing)."""
    if hashlib.sha256(XKCD_RAW.read_bytes()).hexdigest() != XKCD_RAW_SHA256:
        raise RuntimeError("raw XKCD file has changed; re-download it or update SOURCE.md")

    raw = read_raw_xkcd()
    raw_names = {n for n, _ in raw}
    decisions = load_decisions()

    # Every decision must refer to a real entry with the same HEX, so a typo in the CSV fails loudly.
    for name, row in decisions.items():
        if name not in raw_names or dict(raw)[name] != row["hex"]:
            raise ValueError(f"decision row does not match the raw file: {name} {row['hex']}")
        if row["action"] not in {"drop", "rename"}:
            raise ValueError(f"unknown action for {name}: {row['action']}")

    colours = []
    for name, hex_code in raw:
        row = decisions.get(name)
        if row and row["action"] == "drop":
            continue
        note = ""
        if row and row["action"] == "rename":
            note = f"renamed from '{name}' ({row['category']} name)"
            name = row["new_name"]
        colours.append({"name": name, "hex": hex_code, "rgb": list(hex_to_rgb(hex_code)), "note": note})

    names = [c["name"] for c in colours]
    if len(names) != len(set(names)):
        raise ValueError("a rename created a duplicate name")

    # Lab is rounded first, so families are computed from exactly the values stored in the JSON
    # (the app rebuilds the examples from the JSON and must get the same answers).
    lab = srgb8_to_lab(np.array([c["rgb"] for c in colours])).round(4)
    for c, l in zip(colours, lab):
        c["lab"] = [float(v) for v in l]
    ex_lab, ex_fam = family_examples(colours)
    families, gaps = assign_families(lab, ex_lab, ex_fam)
    for c, fam, gap in zip(colours, families, gaps):
        # A name with exactly one basic word always gets that family, so name and family
        # never contradict (e.g. "very light pink" is pink, even though its chroma is low).
        c["family"] = basic_word(c["name"]) or str(fam)
        c["family_gap"] = round(float(gap), 2)
    return colours


def main() -> None:
    colours = build()
    OUTPUT_JSON.write_text(json.dumps(colours, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {len(colours)} colours to {OUTPUT_JSON.relative_to(DATA_DIR.parent)}")

    ex_lab, ex_fam = family_examples(colours)
    print(f"family examples: {len(ex_fam)}; leave-one-out agreement with name words: "
          f"{100 * leave_one_out_agreement(ex_lab, ex_fam):.1f}% (method choice only, not accuracy)")

    print("\nColours per family:")
    for fam in BASIC_TERMS:
        print(f"  {fam:<7} {sum(c['family'] == fam for c in colours):>4}")

    print("\n20 most borderline colours (smallest gap between the two closest families):")
    for c in sorted(colours, key=lambda c: c["family_gap"])[:20]:
        print(f"  {c['name']:<22} {c['hex']}  family={c['family']:<7} gap={c['family_gap']:.2f}")


if __name__ == "__main__":
    main()
