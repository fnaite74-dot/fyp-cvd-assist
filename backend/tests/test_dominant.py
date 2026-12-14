"""Dominant colour extraction and naming tests (Phase 1, Step 3).

All images are generated here, so the true colours and proportions are known exactly.
"""

import json
import time

import numpy as np
import pytest

from app.config import DATA_DIR
from app.services.color_id.ciede2000 import ciede2000
from app.services.color_id.color_space import lab_to_srgb8, srgb8_to_lab
from app.services.color_id.dominant import MAX_COLOURS, extract_dominant_colours
from app.services.color_id.naming import describe_rgb

RED, BLUE, YELLOW, GREEN = (200, 30, 40), (30, 60, 170), (240, 210, 40), (40, 150, 60)


def blocks(colours_and_shares, size=(512, 512), noise=0.0, seed=0) -> np.ndarray:
    """Horizontal bands of solid colour; band heights follow the given shares. Optional noise."""
    h, w = size
    img = np.zeros((h, w, 3), dtype=np.float64)
    top = 0
    for i, (rgb, share) in enumerate(colours_and_shares):
        bottom = h if i == len(colours_and_shares) - 1 else top + round(share * h)
        img[top:bottom] = rgb
        top = bottom
    if noise:
        img += np.random.default_rng(seed).normal(0, noise, img.shape)
    return np.clip(np.rint(img), 0, 255).astype(np.uint8)


def match(result, expected):
    """For each expected (rgb, share), the found colour closest to it: (dE00, percentage error)."""
    found_lab = srgb8_to_lab(np.array([c["rgb"] for c in result["colours"]]))
    out = []
    for rgb, share in expected:
        d = ciede2000(srgb8_to_lab(rgb), found_lab)
        i = int(np.argmin(d))
        out.append((float(d[i]), abs(result["colours"][i]["percentage"] - 100 * share)))
    return out


def test_tc_ci_18_three_known_colours():
    """TC-CI-18: 3 solid colours (60/30/10%) -> 3 colours, dE00 < 2, percentages within 2 points."""
    expected = [(RED, 0.6), (BLUE, 0.3), (YELLOW, 0.1)]
    result = extract_dominant_colours(blocks(expected))
    assert len(result["colours"]) == 3
    for de, pct_err in match(result, expected):
        assert de < 2 and pct_err <= 2


def test_tc_ci_19_single_colour():
    """TC-CI-19: a plain image gives exactly one colour covering 100%."""
    result = extract_dominant_colours(blocks([(GREEN, 1.0)]))
    assert len(result["colours"]) == 1
    assert result["colours"][0]["percentage"] == 100.0
    assert result["colours"][0]["rgb"] == list(GREEN)


def test_tc_ci_20_single_colour_with_noise_merges_to_one():
    """TC-CI-20: one colour + mild noise -> K-Means path, near-identical clusters merged to 1."""
    result = extract_dominant_colours(blocks([(GREEN, 1.0)], noise=3, seed=1))
    assert len(result["colours"]) == 1
    assert ciede2000(srgb8_to_lab(result["colours"][0]["rgb"]), srgb8_to_lab(GREEN)) < 2


def test_tc_ci_21_four_colours_with_noise():
    """TC-CI-21: 4 colours + noise (sigma 8) -> 4 colours, dE00 < 2, percentages within 2 points."""
    expected = [(RED, 0.4), (BLUE, 0.3), (YELLOW, 0.2), (GREEN, 0.1)]
    result = extract_dominant_colours(blocks(expected, noise=8, seed=2))
    assert len(result["colours"]) == 4
    for de, pct_err in match(result, expected):
        assert de < 2 and pct_err <= 2


def test_tc_ci_22_deterministic():
    """TC-CI-22: the same image always gives the same result (fixed random_state)."""
    img = blocks([(RED, 0.5), (BLUE, 0.5)], noise=10, seed=3)
    assert extract_dominant_colours(img) == extract_dominant_colours(img)


def test_tc_ci_23_transparent_pixels_ignored():
    """TC-CI-23: fully transparent pixels are not counted, whatever their RGB value."""
    rgb = blocks([(RED, 0.5), (BLUE, 0.5)])
    alpha = np.full(rgb.shape[:2], 255, dtype=np.uint8)
    alpha[rgb.shape[0] // 2 :] = 0  # hide the blue half
    result = extract_dominant_colours(np.dstack([rgb, alpha]))
    assert len(result["colours"]) == 1
    assert result["colours"][0]["rgb"] == list(RED)


def test_tc_ci_24_small_areas_hidden_and_max_eight():
    """TC-CI-24: a 1% colour is hidden and counted in 'other'; never more than 8 colours."""
    result = extract_dominant_colours(blocks([(RED, 0.59), (BLUE, 0.4), (YELLOW, 0.01)]))
    assert [c["rgb"] for c in result["colours"]] == [list(RED), list(BLUE)]
    assert result["other_percentage"] == pytest.approx(1.0, abs=0.5)

    rng = np.random.default_rng(4)
    many = [(tuple(rng.integers(0, 256, 3)), 1 / 12) for _ in range(12)]
    assert len(extract_dominant_colours(blocks(many, noise=4))["colours"]) <= MAX_COLOURS


def test_tc_ci_25_naming_exact_reference_colours():
    """TC-CI-25: every reference colour is named as itself, with its own family."""
    colours = json.loads((DATA_DIR / "colors.json").read_text(encoding="utf-8"))
    for c in colours:
        info = describe_rgb(c["rgb"])
        assert (info["name"], info["family"], info["delta_e"]) == (c["name"], c["family"], 0.0), c["name"]


def test_tc_ci_26_explanation_text():
    """TC-CI-26: explanation states name, family and percentage in plain words."""
    result = extract_dominant_colours(blocks([(RED, 0.75), (BLUE, 0.25)]))
    for c in result["colours"]:
        assert c["name"].lower() in c["explanation"].lower()
        assert f"shade of {c['family']}" in c["explanation"]
        assert f"{c['percentage']:.0f}%" in c["explanation"]
    assert "neutral" in describe_rgb([128, 128, 128])["explanation"]


def test_tc_ci_27_lab_to_srgb_round_trip():
    """TC-CI-27: every 8-bit colour on a grid survives RGB -> Lab -> RGB unchanged."""
    levels = np.arange(0, 256, 15)
    grid = np.stack(np.meshgrid(levels, levels, levels, indexing="ij"), axis=-1).reshape(-1, 3)
    np.testing.assert_array_equal(lab_to_srgb8(srgb8_to_lab(grid)), grid)


def test_tc_ci_28_speed_12_megapixels():
    """TC-CI-28: extraction on a noisy 12 MP image (4000x3000) under 5 s on the dev laptop.

    Machine-dependent: covers extraction only; the endpoint (decode + extraction) is timed in Step 4.
    """
    img = blocks([(RED, 0.3), (BLUE, 0.3), (YELLOW, 0.2), (GREEN, 0.2)], size=(3000, 4000), noise=10, seed=5)
    start = time.perf_counter()
    result = extract_dominant_colours(img)
    elapsed = time.perf_counter() - start
    print(f"\n12 MP extraction: {elapsed:.2f} s, {len(result['colours'])} colours")
    assert elapsed < 5
