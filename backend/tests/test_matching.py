"""Colour matching rule tests (Phase 2, Step 3)."""

import numpy as np
import pytest

from app.services.clothing.matching import (
    PROFILES,
    WARNING_DE00,
    cvd_warning,
    rule_targets,
    suggest,
)
from app.services.color_id.ciede2000 import ciede2000
from app.services.color_id.color_space import lab_to_linear_rgb, lab_to_lch, srgb8_to_lab
from app.services.color_id.families import NEUTRAL_CHROMA
from app.services.color_id.naming import describe_rgb
from app.services.cvd_simulation import simulate_srgb8

RED, GREEN = [200, 60, 50], [90, 140, 40]  # the red/green pair from TC-CV-05


def random_bases(n=200, seed=0):
    return np.random.default_rng(seed).integers(0, 256, (n, 3))


def angle_close(a, b, tol=1e-6) -> bool:
    """True if two angles are equal modulo 360 (so -180 and +180 count as equal)."""
    return abs((a - b + 180) % 360 - 180) <= tol


def test_tc_cm_08_hue_offsets_exact():
    """TC-CM-08: chromatic garments -> targets at exactly +180 (complementary), +/-30 (analogous),
    +/-120 (triadic); chroma kept unless a screen cannot show it at the new lightness."""
    for rgb in random_bases():
        lab = srgb8_to_lab(rgb)
        L, C, h = lab_to_lch(lab)
        if C < NEUTRAL_CHROMA:
            continue
        for t in rule_targets(lab):
            tL, tC, th = lab_to_lch(t["lab"])
            assert tC <= C + 1e-6
            if tC > 1:  # hue is only meaningful when there is some chroma left
                assert angle_close(th, h + t["hue_offset"])
            if not t["chroma_reduced"]:
                assert tC == pytest.approx(C, abs=1e-6)


def test_tc_cm_23_lightness_gap_at_least_25():
    """TC-CM-23: chromatic garments -> every suggestion is >= 25 L* away (lighter if the garment is
    dark, darker if light); after rounding to 8-bit colours the gap stays >= 24.5."""
    for rgb in random_bases(seed=4):
        lab = srgb8_to_lab(rgb)
        L, C, _ = lab_to_lch(lab)
        if C < NEUTRAL_CHROMA:
            continue
        for t in rule_targets(lab):
            tL = lab_to_lch(t["lab"])[0]
            assert abs(tL - L) >= 25 - 1e-9
            assert (tL > L) == (L < 50)  # direction: lighter for dark garments
            assert 0 <= tL <= 100
        for s in suggest(rgb):
            assert abs(lab_to_lch(srgb8_to_lab(s["rgb"]))[0] - L) >= 24.5, (list(rgb), s)


def test_tc_cm_09_neutrals_get_neutral_rules_only():
    """TC-CM-09: black, white, greys and low-chroma garments -> only neutral rules, all suggestions neutral."""
    for rgb in [[0, 0, 0], [255, 255, 255], [128, 128, 128], [200, 200, 200], [120, 118, 112]]:
        s = suggest(rgb)
        assert [x["rule"] for x in s] == ["contrasting neutral", "tonal neutral"]
        for x in s:
            assert lab_to_lch(srgb8_to_lab(x["rgb"]))[1] < NEUTRAL_CHROMA, (rgb, x)


def test_tc_cm_10_neutral_suggestions_differ_in_lightness():
    """TC-CM-10: the two neutral suggestions differ from the garment and from each other by >= 15 L*."""
    for rgb in [[0, 0, 0], [255, 255, 255], [128, 128, 128], [200, 200, 200], [60, 60, 60]]:
        L0 = lab_to_lch(srgb8_to_lab(rgb))[0]
        Ls = [lab_to_lch(srgb8_to_lab(x["rgb"]))[0] for x in suggest(rgb)]
        assert abs(Ls[0] - L0) >= 15 and abs(Ls[1] - L0) >= 15 and abs(Ls[0] - Ls[1]) >= 15, (rgb, L0, Ls)


def test_tc_cm_11_every_suggestion_displayable():
    """TC-CM-11: for 200 random garment colours every target (incl. neutral ones) is inside sRGB."""
    for rgb in random_bases(seed=1):
        for t in rule_targets(srgb8_to_lab(rgb)):
            lin = lab_to_linear_rgb(t["lab"])
            assert lin.min() >= -1e-6 and lin.max() <= 1 + 1e-6, (list(rgb), t["rule"])


def test_tc_cm_12_warning_only_for_chosen_profile():
    """TC-CM-12: red/green pair -> warning for deutan only; never for profile none."""
    assert cvd_warning(RED, GREEN, "deutan") is not None
    assert cvd_warning(RED, GREEN, "tritan") is None
    assert cvd_warning(RED, GREEN, "none") is None
    for rgb in random_bases(50, seed=2):
        assert all(x["warning"] is None for x in suggest(rgb, "none"))


def test_tc_cm_13_warning_threshold():
    """TC-CM-13: a warning appears exactly when the simulated dE00 is below the (provisional) threshold."""
    for rgb in random_bases(60, seed=3):
        for s in suggest(rgb, "protan"):
            a, b = simulate_srgb8(np.array(rgb), "protan"), simulate_srgb8(np.array(s["rgb"]), "protan")
            d = float(ciede2000(srgb8_to_lab(a), srgb8_to_lab(b)))
            assert (s["warning"] is not None) == (d < WARNING_DE00)


def test_tc_cm_14_output_fields_and_invalid_profile():
    """TC-CM-14: each suggestion has name, family, hex, rgb, rule, reason, warning; unknown profile -> ValueError."""
    s = suggest(RED, "deutan")
    assert len(s) == 5
    for x in s:
        assert set(x) == {"name", "family", "hex", "rgb", "rule", "reason", "warning"}
        assert x["reason"]
    assert set(PROFILES) == {"none", "protan", "deutan", "tritan"}
    with pytest.raises(ValueError):
        suggest(RED, "achromat")


def test_tc_cm_15_grey_family_with_clear_hue_gets_colour_rules():
    """TC-CM-15: "grey teal" (family grey, C* 25.8) -> colour-wheel rules, not neutral rules."""
    rgb = [104, 164, 140]
    assert describe_rgb(rgb)["family"] == "grey"
    assert [x["rule"] for x in suggest(rgb)][0] == "complementary"
