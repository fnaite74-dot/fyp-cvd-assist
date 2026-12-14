"""Original dot plates for a short, NON-DIAGNOSTIC colour vision screening (generated with Pillow).

Nothing here is copied from Ishihara or any other published plate set: dots are placed on a jittered
hexagonal grid, and digits are drawn as thick seven-segment strokes from rectangles (no font files).

Colours (approved design, docs/ir-deviations.md item 17):
- Type plates (protan, deutan, tritan): figure and background colours with EQUAL lightness that are
  clearly different for typical vision (>= 20 dE00) but nearly identical under that type's Machado
  (2009) simulation at severity 1.0 (< 11 dE00, the chart threshold).
- Control plates: dark figure on a light background that stays clearly different (>= 20 dE00) under
  all three simulations, so they should be readable by everyone.
- Every dot gets random lightness noise (+/- LIGHTNESS_NOISE L*), so on type plates the digit cannot be
  read from light/dark alone.

Plates are generated in memory from a seed; nothing is stored.
"""

import base64
import io
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw

from app.services.color_id.ciede2000 import ciede2000
from app.services.color_id.color_space import lab_to_lch, lab_to_srgb8, srgb8_to_lab
from app.services.cvd_simulation import CVD_TYPES, simulate_srgb8

PLATE_SIZE = 360
PLATE_RADIUS = 172
BACKGROUND_RGB = (238, 238, 238)  # neutral, same between all dots, so it carries no cue
PLATE_TYPES = ["control"] * 2 + ["protan"] * 3 + ["deutan"] * 3 + ["tritan"] * 3  # 11 plates (approved)
DIGITS = list(range(2, 10))
LIGHTNESS_NOISE = 8.0  # +/- L* per dot (uniform)
ORIGINAL_MIN_DE00 = 20.0
SIMULATED_MAX_DE00 = 11.0  # same value as the chart check threshold
CONTROL_MIN_DE00 = 20.0
PAIR_SEARCH_SEED = 2026
GRID_SPACING = 11.0  # distance between dot centres on the hexagonal grid (px)

# Seven-segment digits: a top, b top-right, c bottom-right, d bottom, e bottom-left, f top-left, g middle.
SEGMENTS = {2: "abged", 3: "abgcd", 4: "fgbc", 5: "afgcd", 6: "afgedc", 7: "abc", 8: "abcdefg", 9: "abcdfg"}


# ---------------- colour pairs ----------------
@lru_cache(maxsize=1)
def colour_pairs() -> dict:
    """{"protan": [(fig_rgb, bg_rgb), x3], "deutan": [...], "tritan": [...], "control": [x2]}.

    Deterministic search (seed PAIR_SEARCH_SEED) over random sRGB colours. Type pairs: |dL*| < 1,
    original >= 20, simulated (that type) < 11; picked by smallest simulated difference, with the figure
    hues of the chosen pairs at least 40 degrees apart. The pairs are NOT chosen for protan/deutan
    separation (that is measured and reported, not tuned).
    """
    rng = np.random.default_rng(PAIR_SEARCH_SEED)
    cand = rng.integers(0, 256, (1500, 3))
    lab = srgb8_to_lab(cand)
    lch = lab_to_lch(lab)
    out = {}

    # Type pairs: mid lightness and moderate chroma, so +/- 8 L* noise stays displayable.
    sel = (lch[:, 0] >= 52) & (lch[:, 0] <= 66) & (lch[:, 1] >= 20) & (lch[:, 1] <= 45)
    c, l, ch = cand[sel], lab[sel], lch[sel]
    i, j = np.triu_indices(len(c), k=1)
    same_l = np.abs(l[i, 0] - l[j, 0]) < 1.0
    i, j = i[same_l], j[same_l]
    orig = ciede2000(l[i], l[j])
    for t in CVD_TYPES:
        s = srgb8_to_lab(simulate_srgb8(c, t))
        sim = ciede2000(s[i], s[j])
        ok = np.nonzero((orig >= ORIGINAL_MIN_DE00) & (sim < SIMULATED_MAX_DE00))[0]
        chosen, hues = [], []
        for k in ok[np.argsort(sim[ok])]:
            h = ch[i[k], 2]
            if all(abs((h - h2 + 180) % 360 - 180) >= 40 for h2 in hues):
                chosen.append((tuple(int(v) for v in c[i[k]]), tuple(int(v) for v in c[j[k]])))
                hues.append(h)
            if len(chosen) == 3:
                break
        if len(chosen) < 3:
            raise RuntimeError(f"not enough confusion pairs found for {t}")
        out[t] = chosen

    # Control pairs: dark figure (L* 30-45) on light background (L* 70-85), different under every type.
    dark = np.nonzero((lch[:, 0] >= 30) & (lch[:, 0] <= 45) & (lch[:, 1] >= 20))[0]
    light = np.nonzero((lch[:, 0] >= 70) & (lch[:, 0] <= 85) & (lch[:, 1] >= 10))[0]
    sims = {t: srgb8_to_lab(simulate_srgb8(cand, t)) for t in CVD_TYPES}
    controls = []
    for a in dark:
        for b in light:
            if ciede2000(lab[a], lab[b]) < ORIGINAL_MIN_DE00:
                continue
            if all(ciede2000(sims[t][a], sims[t][b]) >= CONTROL_MIN_DE00 for t in CVD_TYPES):
                controls.append((tuple(int(v) for v in cand[a]), tuple(int(v) for v in cand[b])))
                break
        if len(controls) == 2:
            break
    out["control"] = controls
    return out


# ---------------- plate list from a seed ----------------
def plate_specs(seed: int) -> list[dict]:
    """The 11 plates of one test: type, digit, colours and layout seed. Same seed -> same plates."""
    rng = np.random.default_rng(seed)
    types = [PLATE_TYPES[k] for k in rng.permutation(len(PLATE_TYPES))]
    pairs = colour_pairs()
    used = {t: 0 for t in pairs}
    specs = []
    for t in types:
        fig, bg = pairs[t][used[t]]
        used[t] += 1
        specs.append({"type": t, "digit": int(rng.choice(DIGITS)), "figure_rgb": fig, "background_rgb": bg,
                      "layout_seed": int(rng.integers(0, 2**31))})
    return specs


# ---------------- drawing ----------------
def _digit_mask(digit: int) -> np.ndarray:
    """Boolean PLATE_SIZE x PLATE_SIZE mask of a thick seven-segment digit, centred."""
    w, h, s = 150, 230, 34  # digit box width, height, stroke
    x0, y0 = (PLATE_SIZE - w) // 2, (PLATE_SIZE - h) // 2
    xm, ym = x0 + w, y0 + h // 2
    rects = {
        "a": (x0, y0, xm, y0 + s), "d": (x0, y0 + h - s, xm, y0 + h), "g": (x0, ym - s // 2, xm, ym + s // 2),
        "f": (x0, y0, x0 + s, ym + s // 2), "e": (x0, ym - s // 2, x0 + s, y0 + h),
        "b": (xm - s, y0, xm, ym + s // 2), "c": (xm - s, ym - s // 2, xm, y0 + h),
    }
    img = Image.new("1", (PLATE_SIZE, PLATE_SIZE), 0)
    d = ImageDraw.Draw(img)
    for seg in SEGMENTS[digit]:
        d.rectangle(rects[seg], fill=1)
    return np.array(img, dtype=bool)


def plate_dots(spec: dict) -> dict:
    """Dot centres, radii, figure/background flag and final RGB (after lightness noise)."""
    rng = np.random.default_rng(spec["layout_seed"])
    rows = np.arange(0, PLATE_SIZE + GRID_SPACING, GRID_SPACING * np.sqrt(3) / 2)
    pts = []
    for r, y in enumerate(rows):
        xs = np.arange((r % 2) * GRID_SPACING / 2, PLATE_SIZE + GRID_SPACING, GRID_SPACING)
        pts += [(x, y) for x in xs]
    pts = np.array(pts) + rng.uniform(-1.0, 1.0, (len(pts), 2))  # jitter
    c = PLATE_SIZE / 2
    inside = np.hypot(pts[:, 0] - c, pts[:, 1] - c) <= PLATE_RADIUS
    pts = pts[inside]
    # Two neighbours are >= 11 - 2*1.0 = 9 px apart, so radii up to 4.5 never overlap.
    radius = rng.uniform(3.5, 4.5, len(pts))
    mask = _digit_mask(spec["digit"])
    xi = np.clip(pts[:, 0].astype(int), 0, PLATE_SIZE - 1)
    yi = np.clip(pts[:, 1].astype(int), 0, PLATE_SIZE - 1)
    is_figure = mask[yi, xi]

    base = np.where(is_figure[:, None], np.array(spec["figure_rgb"]), np.array(spec["background_rgb"]))
    lab = srgb8_to_lab(base)
    lab[:, 0] += rng.uniform(-LIGHTNESS_NOISE, LIGHTNESS_NOISE, len(pts))
    rgb = lab_to_srgb8(lab)
    return {"xy": pts, "radius": radius, "is_figure": is_figure, "rgb": rgb}


def render_plate(spec: dict) -> Image.Image:
    dots = plate_dots(spec)
    img = Image.new("RGB", (PLATE_SIZE, PLATE_SIZE), BACKGROUND_RGB)
    d = ImageDraw.Draw(img)
    for (x, y), r, col in zip(dots["xy"], dots["radius"], dots["rgb"]):
        d.ellipse((x - r, y - r, x + r, y + r), fill=tuple(int(v) for v in col))
    return img


def plate_png_data_url(spec: dict) -> str:
    buf = io.BytesIO()  # in memory only
    render_plate(spec).save(buf, "PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")
