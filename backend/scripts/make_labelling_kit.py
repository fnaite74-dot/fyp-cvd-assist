"""Generate the colour-patch labelling kit (Phase 1, Step 6b).

Run from backend/:  .venv\\Scripts\\python -m scripts.make_labelling_kit

Writes to docs/labelling/:
- patches.csv          the 60 patches with their exact colours (for analysis; NOT shown to labellers)
- patches.html         offline viewer: one large patch at a time, ID only, no names or codes
- patch_sheet.html     printable answer sheet (one copy per labeller)

Patch design (approved, method e), fixed seed so it is reproducible:
- 54 chromatic patches: 9 hue sectors (40 degrees each) x 3 lightness bands x 2 chroma bands.
  One random colour per cell: L* and h uniform in the cell; then C_max = the highest chroma a
  screen (sRGB) can show at that L* and h. Chroma bands are RELATIVE to it:
  low = C* uniform in [10, 10 + half of (C_max - 10)], high = the upper half up to C_max.
  (Fixed bands were impossible: dark hue 200-240 can only reach C* 29.5 on an sRGB screen.)
  Colours are NOT taken from XKCD, so the evaluation is not circular.
- 6 neutral patches: C* < 3, one in each of 6 lightness bands from L* 5 to 95.
- Order is shuffled, then IDs P01..P60 are given in the shuffled order.
"""

import csv
import html

import numpy as np

from app.config import BACKEND_DIR
from app.services.color_id.color_space import lab_to_linear_rgb, lab_to_lch, lab_to_srgb8, srgb8_to_lab

SEED = 2026
OUT = BACKEND_DIR.parent / "docs" / "labelling"
HUE_SECTORS = [(h, h + 40) for h in range(0, 360, 40)]
LIGHTNESS_BANDS = {"dark": (20, 45), "medium": (45, 70), "light": (70, 95)}
CHROMA_BANDS = {"low": (0.0, 0.5), "high": (0.5, 1.0)}  # fractions of the range [10, C_max]
MIN_CHROMA = 10.0  # chromatic patches stay clearly above the neutral limit (9.0)
NEUTRAL_L = [(5, 20), (20, 35), (35, 50), (50, 65), (65, 80), (80, 95)]
MAX_TRIES = 10_000
TERMS = ["black", "white", "grey", "red", "orange", "yellow", "green", "blue", "purple", "pink", "brown", "unsure"]


def in_gamut(lab) -> bool:
    lin = lab_to_linear_rgb(lab)
    return bool(np.all((lin >= 0) & (lin <= 1)))


def lch_to_lab(L: float, C: float, h: float) -> np.ndarray:
    return np.array([L, C * np.cos(np.radians(h)), C * np.sin(np.radians(h))])


def max_chroma(L: float, h: float) -> float:
    """Highest in-gamut chroma at this L* and hue, by bisection (in-gamut chroma is 0..C_max)."""
    lo, hi = 0.0, 150.0
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if in_gamut(lch_to_lab(L, mid, h)) else (lo, mid)
    return lo


def sample_chromatic(rng, L_rng, frac_rng, h_rng) -> np.ndarray:
    for _ in range(MAX_TRIES):
        L, h = rng.uniform(*L_rng), rng.uniform(*h_rng)
        c_max = max_chroma(L, h)
        if c_max <= MIN_CHROMA + 1:
            continue  # this L*, h cannot be clearly coloured on screen; draw again
        frac = rng.uniform(*frac_rng)
        # Slightly inside the edge (x0.999) so rounding to 8 bits cannot push it out of gamut.
        C = (MIN_CHROMA + frac * (c_max - MIN_CHROMA)) * 0.999
        return lch_to_lab(L, C, h)
    raise RuntimeError(f"no usable colour for L{L_rng} h{h_rng}")


def sample_neutral(rng, L_rng) -> np.ndarray:
    return lch_to_lab(rng.uniform(*L_rng), rng.uniform(0, 3), rng.uniform(0, 360))


def make_patches() -> list[dict]:
    rng = np.random.default_rng(SEED)
    cells = []
    for h_rng in HUE_SECTORS:
        for l_name, L_rng in LIGHTNESS_BANDS.items():
            for c_name, frac_rng in CHROMA_BANDS.items():
                lab = sample_chromatic(rng, L_rng, frac_rng, h_rng)
                cells.append((f"hue {h_rng[0]}-{h_rng[1]}, {l_name}, {c_name} chroma", lab))
    for L_rng in NEUTRAL_L:
        cells.append((f"neutral, L {L_rng[0]}-{L_rng[1]}", sample_neutral(rng, L_rng)))

    order = rng.permutation(len(cells))
    patches = []
    for i, idx in enumerate(order, start=1):
        stratum, lab = cells[idx]
        rgb = lab_to_srgb8(lab)  # the colour actually shown (rounded to 8 bits)
        shown_lab = srgb8_to_lab(rgb)
        L, C, h = lab_to_lch(shown_lab)
        patches.append({
            "patch_id": f"P{i:02d}", "hex": "#{:02x}{:02x}{:02x}".format(*rgb),
            "r": int(rgb[0]), "g": int(rgb[1]), "b": int(rgb[2]),
            "L": round(float(L), 2), "C": round(float(C), 2), "h": round(float(h), 1), "stratum": stratum,
        })
    return patches


def viewer_html(patches: list[dict]) -> str:
    colours = ",".join(f'["{p["patch_id"]}","{p["hex"]}"]' for p in patches)
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Colour patches</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
  /* Mid-grey surround (L* about 50) so the background does not push colours lighter or darker. */
  html, body {{ margin: 0; height: 100%; background: #777777; font-family: Arial, sans-serif; }}
  main {{ height: 100%; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 24px; }}
  #patch {{ width: 55vmin; height: 55vmin; border: 0; }}
  .bar {{ background: #fff; color: #000; padding: 10px 16px; border-radius: 8px; display: flex; gap: 16px; align-items: center; font-size: 20px; }}
  button {{ font-size: 18px; padding: 6px 14px; }}
</style></head>
<body><main>
  <div id="patch" role="img" aria-label="colour patch"></div>
  <div class="bar">
    <button id="prev" type="button">&larr; Previous</button>
    <strong id="label" aria-live="polite"></strong>
    <button id="next" type="button">Next &rarr;</button>
  </div>
</main>
<script>
  // Only the ID is shown. Colour names and codes are deliberately not on this page.
  const patches = [{colours}];
  let i = 0;
  function show() {{
    document.getElementById("patch").style.background = patches[i][1];
    document.getElementById("label").textContent = "Patch " + patches[i][0] + "  (" + (i + 1) + " of " + patches.length + ")";
  }}
  function go(d) {{ i = Math.min(patches.length - 1, Math.max(0, i + d)); show(); }}
  document.getElementById("prev").onclick = () => go(-1);
  document.getElementById("next").onclick = () => go(1);
  document.addEventListener("keydown", e => {{ if (e.key === "ArrowLeft") go(-1); if (e.key === "ArrowRight") go(1); }});
  show();
</script></body></html>
"""


def sheet_html(patches: list[dict]) -> str:
    head = "".join(f"<th>{t}</th>" for t in TERMS)
    rows = "".join(
        f"<tr><td><strong>{html.escape(p['patch_id'])}</strong></td>" + "<td>&#9744;</td>" * len(TERMS) + "</tr>"
        for p in patches
    )
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Patch answer sheet</title>
<style>
  body {{ font-family: Arial, sans-serif; font-size: 12px; margin: 16px; color: #000; }}
  table {{ border-collapse: collapse; width: 100%; }}
  th, td {{ border: 1px solid #000; padding: 3px; text-align: center; }}
  th {{ background: #eee; }}
  @media print {{ tr {{ page-break-inside: avoid; }} }}
</style></head><body>
<h1>Colour patch answer sheet</h1>
<p>Labeller: <strong>A / B</strong> (circle one) &nbsp;&nbsp; Date: __________ &nbsp;&nbsp; Screen: __________ &nbsp;&nbsp; Brightness: _____%</p>
<p>Do you know of any difficulty you have with seeing colours? &nbsp; yes / no / not sure (circle one)</p>
<p>For each patch, tick the <strong>one</strong> colour word that fits best. Tick "unsure" if you cannot decide.
Do not discuss your answers with the other labeller.</p>
<table><thead><tr><th>Patch</th>{head}</tr></thead><tbody>{rows}</tbody></table>
</body></html>
"""


def main() -> None:
    patches = make_patches()
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "patches.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(patches[0]))
        w.writeheader()
        w.writerows(patches)
    (OUT / "patches.html").write_text(viewer_html(patches), encoding="utf-8")
    (OUT / "patch_sheet.html").write_text(sheet_html(patches), encoding="utf-8")
    print(f"wrote {len(patches)} patches to {OUT}")
    neutral = sum(p["stratum"].startswith("neutral") for p in patches)
    print(f"neutral: {neutral}, chromatic: {len(patches) - neutral}")
    print(f"L* range {min(p['L'] for p in patches)}-{max(p['L'] for p in patches)}, "
          f"C* range {min(p['C'] for p in patches)}-{max(p['C'] for p in patches)}")


if __name__ == "__main__":
    main()
