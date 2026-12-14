"""Find the colours used in a map or chart by counting exact colours (approved Phase 3 plan).

Why not K-Means (used for photos): charts are drawn with a few flat colours. A thin line series
covers far less than 2% of the image, and K-Means blends it with the background.

Method:
1. Count every exact RGB colour among the visible pixels (alpha >= 50%).
2. Keep colours covering at least MIN_SHARE of the visible pixels. Anti-aliasing creates many
   in-between colours along edges, each covering very little, so they fall below this.
3. Leave out neutral colours (C* < 9: white background, black text, grey gridlines).
   Limitation (approved): grey series are therefore not checked.
4. Merge colours closer than 3.0 dE00 with the existing merge step from dominant.py (unchanged).
"""

import numpy as np

from app.services.color_id.color_space import lab_to_lch, lab_to_srgb8, srgb8_to_lab
from app.services.color_id.dominant import _merge  # existing merge step, reused unchanged
from app.services.color_id.dominant import extract_dominant_colours  # gradient fallback only
from app.services.color_id.families import NEUTRAL_CHROMA
from app.services.color_id.naming import describe_lab, rgb_to_hex

MIN_SHARE = 0.002  # 0.2% of visible pixels; value from the approved plan, not tuned


def extract_chart_palette(image: np.ndarray) -> dict:
    """image: uint8 RGB or RGBA (H, W, 3|4).

    Returns {"colours": [...], "pixels_analysed": int}; each colour has name, family, hex, rgb,
    percentage (of visible pixels). Sorted by share, largest first.
    """
    if image.ndim != 3 or image.shape[2] not in (3, 4) or image.dtype != np.uint8:
        raise ValueError("expected a uint8 RGB or RGBA image")
    pixels = image[..., :3].reshape(-1, 3)
    if image.shape[2] == 4:
        pixels = pixels[image[..., 3].reshape(-1) >= 128]
    total = len(pixels)
    if total == 0:
        return {"colours": [], "pixels_analysed": 0}

    # One integer per colour (R*65536 + G*256 + B) makes counting fast.
    codes = (pixels[:, 0].astype(np.int32) << 16) | (pixels[:, 1].astype(np.int32) << 8) | pixels[:, 2]
    unique, counts = np.unique(codes, return_counts=True)
    keep = counts / total >= MIN_SHARE
    unique, counts = unique[keep], counts[keep]
    rgb = np.stack([(unique >> 16) & 255, (unique >> 8) & 255, unique & 255], axis=1)

    lab = srgb8_to_lab(rgb)
    chromatic = lab_to_lch(lab)[:, 1] >= NEUTRAL_CHROMA
    if not chromatic.any():
        return {"colours": [], "pixels_analysed": int(total)}
    centres, merged_counts = _merge(lab[chromatic], counts[chromatic])

    colours = []
    for i in np.argsort(-merged_counts):
        rgb8 = lab_to_srgb8(centres[i])
        info = describe_lab(srgb8_to_lab(rgb8))
        colours.append({
            "name": info["name"], "family": info["family"], "hex": rgb_to_hex(rgb8),
            "rgb": [int(v) for v in rgb8], "percentage": round(100 * merged_counts[i] / total, 2),
        })
    return {"colours": colours, "pixels_analysed": int(total)}


# ---------- Fallback for gradient charts (added 2026-12-08, approved design) ----------
# In a gradient almost every pixel is a slightly different colour, so exact counting finds nothing.
# The fallback runs ONLY when exact counting finds 0 colours AND at least this share of the visible
# pixels is clearly coloured (C* >= 9). PROVISIONAL: chosen from test charts 01-06 before file 07 was
# seen: the JPEG thin-line chart has 2.04% coloured pixels (must stay at 0 colours), bar charts 27-36%.
FALLBACK_MIN_COLOURED_SHARE = 0.10


def chart_palette(image: np.ndarray) -> dict:
    """Exact colour counting (unchanged); K-Means fallback only for gradient-like charts.

    Adds "method": "exact" or "approximate_gradient". Fallback colours are representative shades
    found by the existing K-Means extraction (frozen settings) on the coloured pixels only; their
    percentages are converted to % of the whole visible image, like exact counting.
    """
    exact = extract_chart_palette(image)
    if exact["colours"] or exact["pixels_analysed"] == 0:
        return {**exact, "method": "exact"}

    rgb = image[..., :3]
    visible = image[..., 3] >= 128 if image.shape[2] == 4 else np.ones(rgb.shape[:2], bool)
    chroma = lab_to_lch(srgb8_to_lab(rgb.reshape(-1, 3)))[:, 1].reshape(rgb.shape[:2])
    coloured = visible & (chroma >= NEUTRAL_CHROMA)
    share = coloured.sum() / visible.sum()
    if share < FALLBACK_MIN_COLOURED_SHARE:
        return {**exact, "method": "exact"}

    # Grey, black and white pixels become transparent; the existing extraction ignores them.
    rgba = np.dstack([rgb, np.where(coloured, 255, 0).astype(np.uint8)])
    found = extract_dominant_colours(rgba)["colours"]
    colours = [{"name": c["name"], "family": c["family"], "hex": c["hex"], "rgb": c["rgb"],
                "percentage": round(c["percentage"] * share, 2)} for c in found]
    return {"colours": colours, "pixels_analysed": exact["pixels_analysed"], "method": "approximate_gradient"}
