"""Garment segmentation and garment colour tests (Phase 2, Step 2). CM = clothing matching.

Synthetic photos come from tests/synthetic_garments.py (known mask and colour).
Targets IoU >= 0.8 and dE00 < 3 were set in the approved plan before measuring.
"""

import sys
from pathlib import Path

import numpy as np
import pytest

from app.services.clothing.garment import analyse_garment
from app.services.color_id.ciede2000 import ciede2000
from app.services.color_id.color_space import srgb8_to_lab

sys.path.insert(0, str(Path(__file__).parent))
from synthetic_garments import make, true_mask  # noqa: E402

# Each multi-photo test runs in two variants: 3 photos in a normal run, all 10 with -m slow.
# The 3 are simply the first three seeds (not picked for their results).
SEED_SETS = pytest.mark.parametrize(
    "seeds",
    [pytest.param(range(3), id="3 photos"), pytest.param(range(10), id="10 photos", marks=pytest.mark.slow)],
)


def de(a, b) -> float:
    return float(ciede2000(srgb8_to_lab(a), srgb8_to_lab(b)))


def iou(mask: np.ndarray) -> float:
    tm = true_mask(mask.shape[1], mask.shape[0])
    return float((mask & tm).sum() / (mask | tm).sum())


@SEED_SETS
def test_tc_cm_01_garment_detected(seeds):
    """TC-CM-01: synthetic photos (two-tone background) -> detected area overlaps the true garment, IoU >= 0.8."""
    for seed in seeds:
        r = analyse_garment(make(seed)["image"])
        assert r["segmentation"] == "grabcut"
        assert iou(r["mask"]) >= 0.8, seed


@SEED_SETS
def test_tc_cm_02_garment_colour_with_background_60_percent(seeds):
    """TC-CM-02: background about 60% of the photo -> garment colour within dE00 3, for both background types."""
    for one_colour in (False, True):
        for seed in seeds:
            s = make(seed, one_colour_background=one_colour)
            assert de(analyse_garment(s["image"])["garment_colour"]["rgb"], s["garment"]) < 3, (seed, one_colour)


@SEED_SETS
def test_tc_cm_03_segmentation_on_vs_off(seeds):
    """TC-CM-03: garment colour error with vs without segmentation (replaces the on/off notebook).

    With a one-colour background (~63%), the whole-image answer is the background, so
    segmentation must be clearly better. Mean errors are printed for the dev-log.
    """
    for one_colour in (False, True):
        on, off = [], []
        for seed in seeds:
            s = make(seed, one_colour_background=one_colour)
            on.append(de(analyse_garment(s["image"])["garment_colour"]["rgb"], s["garment"]))
            off.append(de(analyse_garment(s["image"], use_whole_image=True)["garment_colour"]["rgb"], s["garment"]))
        label = "one-colour" if one_colour else "two-tone"
        print(f"\n{label} background: mean dE00 with segmentation {np.mean(on):.2f}, "
              f"without {np.mean(off):.2f}; wrong (dE00 >= 3) without: {sum(d >= 3 for d in off)}/{len(off)}")
        assert np.mean(on) < np.mean(off)
        if one_colour:
            assert all(d >= 20 for d in off)  # without segmentation the background colour is returned


def test_tc_cm_04_no_garment_falls_back_to_whole_image():
    """TC-CM-04: a plain photo with nothing to separate -> 'failed_used_whole_image' and its colour."""
    plain = np.full((600, 800, 3), (120, 160, 90), np.float64)
    plain = np.clip(plain + np.random.default_rng(0).normal(0, 4, plain.shape), 0, 255).astype(np.uint8)
    r = analyse_garment(plain)
    assert r["segmentation"] == "failed_used_whole_image"
    assert de(r["garment_colour"]["rgb"], [120, 160, 90]) < 3


def test_tc_cm_05_whole_image_option():
    """TC-CM-05: use_whole_image=True skips detection and uses every pixel."""
    r = analyse_garment(make(0)["image"], use_whole_image=True)
    assert r["segmentation"] == "whole_image"
    assert r["mask"].all()


def test_tc_cm_06_deterministic():
    """TC-CM-06: the same photo gives the same mask and colour every time (fixed GrabCut seed)."""
    img = make(3)["image"]
    a, b = analyse_garment(img), analyse_garment(img)
    assert np.array_equal(a["mask"], b["mask"])
    assert a["garment_colours"] == b["garment_colours"]


def test_tc_cm_07_transparent_background_ignored():
    """TC-CM-07: a cut-out garment (transparent background) -> garment colour, transparency respected."""
    s = make(1, one_colour_background=True)
    alpha = np.where(true_mask(s["image"].shape[1], s["image"].shape[0]), 255, 0).astype(np.uint8)
    r = analyse_garment(np.dstack([s["image"], alpha]))
    assert de(r["garment_colour"]["rgb"], s["garment"]) < 3
