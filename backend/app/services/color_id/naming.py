"""Nearest colour name, family and a plain-language explanation for any colour.

The reference list is data/colors.json (907 cleaned XKCD colours, built in Step 2).
Nearest name = smallest CIEDE2000 distance in CIELAB.
The family shown is the family of the matched name, so name and family never contradict
each other on screen (e.g. "cloudy blue - a shade of blue").
"""

import json
from functools import lru_cache

import numpy as np

from app.config import DATA_DIR
from app.services.color_id.ciede2000 import ciede2000
from app.services.color_id.color_space import lab_to_lch, srgb8_to_lab

COLOURS_JSON = DATA_DIR / "colors.json"

# Wording thresholds for the explanation (presentation only; they do not affect naming).
# Lightness L* runs 0 (black) to 100 (white); 5 equal bands of 20.
_LIGHTNESS_WORDS = [(20, "very dark"), (40, "dark"), (60, "medium"), (80, "light"), (101, "very light")]
# Chroma C*: below 9 is neutral (same limit as the family rule), then muted / clear / vivid.
_CHROMA_WORDS = [(25, "muted"), (50, "clear"), (float("inf"), "vivid")]
_NEUTRAL_CHROMA = 9.0


@lru_cache(maxsize=1)
def _reference() -> tuple[list[dict], np.ndarray]:
    """Load colors.json once per process."""
    colours = json.loads(COLOURS_JSON.read_text(encoding="utf-8"))
    return colours, np.array([c["lab"] for c in colours])


def rgb_to_hex(rgb) -> str:
    r, g, b = (int(v) for v in rgb)
    return f"#{r:02x}{g:02x}{b:02x}"


def _word(value: float, table: list[tuple[float, str]]) -> str:
    return next(word for limit, word in table if value < limit)


def describe_lab(lab) -> dict:
    """Name, family and explanation for one Lab colour (no RGB/HEX; caller adds those)."""
    colours, ref_lab = _reference()
    d = ciede2000(np.asarray(lab, dtype=np.float64), ref_lab)
    best = colours[int(np.argmin(d))]

    L, C, _ = lab_to_lch(lab)
    family = best["family"]
    lightness = _word(L, _LIGHTNESS_WORDS)
    if C < _NEUTRAL_CHROMA or family in ("black", "white", "grey"):
        tone = f"a {lightness} neutral colour (a shade of {family})"
    else:
        tone = f"a {lightness}, {_word(C, _CHROMA_WORDS)} shade of {family}"
    return {
        "name": best["name"],
        "family": family,
        "delta_e": round(float(d.min()), 2),  # how far the colour is from the named reference
        "explanation": f"{best['name'].capitalize()}: {tone}.",
    }


def describe_rgb(rgb) -> dict:
    """Full description of one 8-bit sRGB colour (used for click-on-image picking)."""
    rgb = [int(v) for v in rgb]
    return {"hex": rgb_to_hex(rgb), "rgb": rgb, **describe_lab(srgb8_to_lab(rgb))}
