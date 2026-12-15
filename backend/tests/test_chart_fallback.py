"""Gradient fallback tests (Phase 3, added 2026-12-08). Synthetic images only (NumPy).

The manual test file 07_gradient_bars.png is a third-party watermarked image (licence unknown), so
it is NOT used here (project rule: only self-collected or CC0 test images).
"""

import sys
from pathlib import Path

import cv2
import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parent))  # for synthetic_charts (TC-CH-21)

from app.services.charts.check import check_chart  # noqa: E402
from app.services.charts.palette import FALLBACK_MIN_COLOURED_SHARE, chart_palette, extract_chart_palette  # noqa: E402
from app.services.color_id.color_space import lab_to_lch, srgb8_to_lab  # noqa: E402

RED, YELLOW, GREEN = np.array([235, 30, 20]), np.array([240, 200, 30]), np.array([30, 200, 40])


def gradient_bars(size=(600, 800), bar_rows=(100, 560), n_bars=5, seed=0) -> np.ndarray:
    """Light background, black-outlined bars whose colour runs red (bottom) -> yellow -> green (top)."""
    h, w = size
    img = np.full((h, w, 3), 245.0)
    top, bottom = bar_rows
    t = np.linspace(0, 1, bottom - top)[:, None]  # 0 at the top, 1 at the bottom
    ramp = np.where(t < 0.5, GREEN + (YELLOW - GREEN) * (t / 0.5), YELLOW + (RED - YELLOW) * ((t - 0.5) / 0.5))
    bw = (w - 100) // n_bars
    for i in range(n_bars):
        x0 = 60 + i * bw
        img[top:bottom, x0 : x0 + bw - 30] = ramp[:, None, :]
        img[top - 3 : bottom, x0 - 3 : x0 + bw - 27][[0, 1, 2], :] = 0  # top outline
    img += np.random.default_rng(seed).normal(0, 3, img.shape)
    return np.clip(np.rint(img), 0, 255).astype(np.uint8)


def coloured_share(img) -> float:
    return float((lab_to_lch(srgb8_to_lab(img.reshape(-1, 3)))[:, 1] >= 9).mean())


def test_tc_ch_19_gradient_chart_gets_approximate_colours():
    """TC-CH-19: synthetic red-yellow-green gradient bars -> exact counting finds 0, fallback gives
    'approximate_gradient' colours from both ends of the gradient (a green family and a warm family:
    red, orange or yellow); shares are % of the whole image. Approximate: the warm end may come out as
    an orange blend of red and yellow."""
    img = gradient_bars()
    assert extract_chart_palette(img)["colours"] == []
    r = chart_palette(img)
    assert r["method"] == "approximate_gradient"
    families = {c["family"] for c in r["colours"]}
    assert "green" in families and families & {"red", "orange", "yellow"}, families
    assert sum(c["percentage"] for c in r["colours"]) <= 100 * coloured_share(img) + 0.5


def test_tc_ch_20_flat_charts_unchanged():
    """TC-CH-20: flat-colour charts -> method 'exact' and exactly the same colours as exact counting."""
    for cols in ([(200, 60, 50), (90, 140, 40)], [(0, 114, 178), (230, 159, 0), (204, 121, 167)]):
        img = np.full((300, 400, 3), 255, np.uint8)
        for i, c in enumerate(cols):
            img[50:250, 40 + i * 110 : 120 + i * 110] = c
        r = chart_palette(img)
        assert r["method"] == "exact"
        assert r["colours"] == extract_chart_palette(img)["colours"]


def test_tc_ch_21_grey_and_thin_jpeg_lines_stay_at_zero():
    """TC-CH-21: grey chart (0% coloured) and JPEG thin-line chart (~2% coloured) -> no fallback, 0 colours."""
    grey = np.full((300, 400, 3), 255, np.uint8)
    grey[50:250, 50:150] = 90
    grey[50:250, 200:300] = 170
    assert chart_palette(grey) == {**extract_chart_palette(grey), "method": "exact"}

    synthetic_charts = pytest.importorskip("synthetic_charts", reason="needs matplotlib (requirements-dev.txt)")
    jpeg_lines = synthetic_charts.to_jpeg(synthetic_charts.line_chart([(200, 60, 50), (90, 140, 40), (0, 114, 178)], 2.0))
    assert coloured_share(jpeg_lines) < FALLBACK_MIN_COLOURED_SHARE
    r = chart_palette(jpeg_lines)
    assert r["method"] == "exact" and r["colours"] == []


def test_tc_ch_22_coloured_share_limit():
    """TC-CH-22: a gradient patch covering ~5% of the image -> no fallback (0 colours);
    the same kind of patch covering ~25% -> fallback runs."""
    def patch_image(frac):
        # A true pixel-by-pixel red -> green ramp with noise, so no exact colour reaches 0.2%.
        img = np.full((400, 400, 3), 250.0)
        side = int(400 * np.sqrt(frac))
        t = np.linspace(0, 1, side)[None, :, None]
        img[:side, :side] = RED + (GREEN - RED) * t
        img[:side, :side] += np.random.default_rng(1).normal(0, 3, (side, side, 3))
        return np.clip(np.rint(img), 0, 255).astype(np.uint8)
    small, large = patch_image(0.05), patch_image(0.25)
    assert coloured_share(small) < FALLBACK_MIN_COLOURED_SHARE <= coloured_share(large)
    assert chart_palette(small)["method"] == "exact" and chart_palette(small)["colours"] == []
    assert chart_palette(large)["method"] == "approximate_gradient"


def test_tc_ch_23_photo_like_image_measurement():
    """TC-CH-23: a photo-like colourful image (smooth random colours + noise) goes through the fallback
    and is reduced to a few averaged colours (documents a risk; no special rule). Result is printed."""
    rng = np.random.default_rng(77)
    small = rng.integers(0, 256, (6, 8, 3)).astype(np.float32)
    photo = cv2.resize(small, (800, 600), interpolation=cv2.INTER_CUBIC) + rng.normal(0, 6, (600, 800, 3))
    photo = np.clip(np.rint(photo), 0, 255).astype(np.uint8)
    r = check_chart(photo)
    print(f"\nphoto-like image: method {r['palette_method']}, {len(r['colours'])} colours "
          f"{[c['name'] for c in r['colours']]}, {len(r['pairs'])} flagged pairs")
    assert r["palette_method"] == "approximate_gradient"
    assert 1 <= len(r["colours"]) <= 8


def test_tc_ch_24_response_reports_method():
    """TC-CH-24: check_chart reports palette_method: 'exact' for a flat chart, 'approximate_gradient' for gradients."""
    flat = np.full((300, 400, 3), 255, np.uint8)
    flat[50:250, 50:150] = (200, 60, 50)
    assert check_chart(flat)["palette_method"] == "exact"
    assert check_chart(gradient_bars())["palette_method"] == "approximate_gradient"
