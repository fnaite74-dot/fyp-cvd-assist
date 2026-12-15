"""Rule-based colour suggestions for a garment colour, with CVD warnings.

Coloured garments (chroma C* >= 9): rotate the hue in LCh and shift the lightness:
  complementary  h + 180        strong contrast
  analogous      h - 30, h + 30 calm, matching look
  triadic        h - 120, h + 120 lively but balanced
  lightness      L* + 25 if the garment is dark (L* < 50), else L* - 25
                 (so a dark garment gets lighter partners and a light garment darker ones;
                 the result always stays within 0-100: at most 75, at least 25)
If the rotated colour cannot be shown on a screen (outside sRGB), only its chroma is reduced
until it fits; L* and h stay exact.

Why the lightness shift (changed 2026-12-08): keeping the garment's L* gave a navy garment only
very dark suggestions (very dark green, chocolate), and every suggestion had almost no lightness
contrast with the garment. A 25 L* gap is a DOCUMENTED DESIGN RULE chosen for visible contrast,
not a claim of correct fashion advice. Lightness contrast also helps people with CVD, who rely
on lightness more than hue.

Neutral garments (C* < 9, the same limit the colour families use): hue rotation is meaningless
(a grey has no real hue), so two neutral rules are used instead. The family is NOT used here:
names like "grey teal" (C* 25.8) or "greyblue" (C* 38) have a grey family but a clear hue
(3.3% of 2,000 random colours had C* >= 9 with a black/white/grey family).
  contrasting neutral  L* = 20 if the garment is light (L* >= 50), else L* = 90
  tonal neutral        same neutral, 25 L* away, on the OPPOSITE side from the contrasting
                       neutral if that stays within L* 5-95 (so a mid grey gets one darker and
                       one lighter suggestion), otherwise on the same side (white, black)

CVD warning: for the chosen profile (protan/deutan/tritan, severity 1.0 only in Phase 2),
both colours are simulated (Machado 2009) and compared with CIEDE2000. If the simulated
difference is below WARNING_DE00 the suggestion gets a warning.
This is an assistive suggestion tool, not a diagnosis.
"""

import numpy as np

from app.services.color_id.ciede2000 import ciede2000
from app.services.color_id.color_space import lab_to_linear_rgb, lab_to_lch, lab_to_srgb8, srgb8_to_lab
from app.services.color_id.families import NEUTRAL_CHROMA
from app.services.color_id.naming import describe_lab, rgb_to_hex
from app.services.cvd_simulation import CVD_TYPES, simulate_srgb8

PROFILES = ("none",) + CVD_TYPES
LIGHTNESS_GAP = 25.0  # L* difference between a coloured garment and each suggestion (design rule)
SEVERITY = 1.0  # approved: full severity only in Phase 2
# PROVISIONAL: below this simulated dE00 two colours are flagged as possibly looking similar.
# Not justified by data; kept at 10 by a decision on 2026-12-08 (charts use 11,
# from notebook 03). See docs/dev-log.md (Phase 3) and docs/ir-deviations.md #5.
WARNING_DE00 = 10.0

RULES = [
    ("complementary", 180, "Opposite on the colour wheel: a strong, clear contrast."),
    ("analogous", -30, "Next to it on the colour wheel: a calm, matching look."),
    ("analogous", 30, "Next to it on the colour wheel: a calm, matching look."),
    ("triadic", -120, "One third of the way round the colour wheel: lively but balanced."),
    ("triadic", 120, "One third of the way round the colour wheel: lively but balanced."),
]
CVD_NAMES = {"protan": "protan (red-weak)", "deutan": "deutan (green-weak)", "tritan": "tritan (blue-weak)"}


def _lch_to_lab(L: float, C: float, h: float) -> np.ndarray:
    return np.array([L, C * np.cos(np.radians(h)), C * np.sin(np.radians(h))])


def _in_gamut(lab: np.ndarray) -> bool:
    lin = lab_to_linear_rgb(lab)
    return bool(np.all((lin >= -1e-9) & (lin <= 1 + 1e-9)))


def fit_chroma(L: float, C: float, h: float) -> float:
    """Largest chroma <= C that a screen can show at this L* and hue (bisection)."""
    if _in_gamut(_lch_to_lab(L, C, h)):
        return C
    lo, hi = 0.0, C
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if _in_gamut(_lch_to_lab(L, mid, h)) else (lo, mid)
    return lo


def is_neutral(lab: np.ndarray) -> bool:
    return lab_to_lch(lab)[1] < NEUTRAL_CHROMA


def rule_targets(base_lab: np.ndarray) -> list[dict]:
    """The target colours of each rule, in Lab, before rounding to 8-bit. All are inside sRGB."""
    L, C, h = (float(v) for v in lab_to_lch(base_lab))
    if is_neutral(base_lab):
        contrast_L = 20.0 if L >= 50 else 90.0
        opposite = L + 25 if contrast_L < L else L - 25  # away from the contrasting neutral
        tonal_L = opposite if 5 <= opposite <= 95 else (L - 25 if contrast_L < L else L + 25)
        # Keep the garment's small chroma and hue (a warm grey stays warm), reduced if a screen
        # cannot show it at the new lightness.
        return [
            {"rule": "contrasting neutral", "lab": _lch_to_lab(contrast_L, fit_chroma(contrast_L, C, h), h),
             "reason": "A neutral with clearly different lightness: clean contrast. Neutrals go with most colours."},
            {"rule": "tonal neutral", "lab": _lch_to_lab(tonal_L, fit_chroma(tonal_L, C, h), h),
             "reason": "The same neutral, lighter or darker: a soft, tonal look."},
        ]
    target_L = L + LIGHTNESS_GAP if L < 50 else L - LIGHTNESS_GAP
    direction = "lighter" if target_L > L else "darker"
    out = []
    for rule, offset, reason in RULES:
        th = (h + offset) % 360
        tc = fit_chroma(target_L, C, th)
        out.append({"rule": rule, "lab": _lch_to_lab(target_L, tc, th),
                    "reason": f"{reason} Shown {direction} than your garment for contrast.",
                    "hue_offset": offset, "chroma_reduced": tc < C - 1e-6})
    return out


def cvd_warning(base_rgb, other_rgb, profile: str) -> str | None:
    """Warning text if the two colours may look similar for this profile, else None."""
    if profile not in PROFILES:
        raise ValueError(f"unknown profile {profile!r}; expected one of {PROFILES}")
    if profile == "none":
        return None
    a = simulate_srgb8(np.array(base_rgb), profile, SEVERITY)
    b = simulate_srgb8(np.array(other_rgb), profile, SEVERITY)
    d = float(ciede2000(srgb8_to_lab(a), srgb8_to_lab(b)))
    if d < WARNING_DE00:
        return (f"May look similar to your garment for people with {CVD_NAMES[profile]} colour vision "
                f"(simulated difference {d:.1f}). Consider a different lightness or a pattern for contrast.")
    return None


def suggest(base_rgb, profile: str = "none") -> list[dict]:
    """Suggestions for a garment colour: name, family, hex, rgb, rule, reason, warning."""
    if profile not in PROFILES:
        raise ValueError(f"unknown profile {profile!r}; expected one of {PROFILES}")
    base_lab = srgb8_to_lab(base_rgb)
    suggestions = []
    for t in rule_targets(base_lab):
        rgb8 = lab_to_srgb8(t["lab"])
        info = describe_lab(srgb8_to_lab(rgb8))  # name the displayed (rounded) colour
        suggestions.append({
            "name": info["name"], "family": info["family"], "hex": rgb_to_hex(rgb8),
            "rgb": [int(v) for v in rgb8], "rule": t["rule"], "reason": t["reason"],
            "warning": cvd_warning(base_rgb, rgb8, profile),
        })
    return suggestions
