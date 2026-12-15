"""Colour maths tests (Phase 1, Step 1). IDs map to the report test table."""

import hashlib

import cv2
import numpy as np
import pytest

from app.config import DATA_DIR
from app.services.color_id.ciede2000 import ciede2000
from app.services.color_id.color_space import (
    lab_to_lch,
    linear_to_srgb,
    srgb8_to_lab,
    srgb_to_lab,
    srgb_to_linear,
)

SHARMA_FILE = DATA_DIR / "sharma2005" / "ciede2000testdata.txt"
SHARMA_SHA256 = "44aebb39107128328add54fbef5ac8ee89909e50508f448a1580adea2058a4b8"


def load_sharma_pairs() -> np.ndarray:
    """Read the authors' file: 34 rows of L1 a1 b1 L2 a2 b2 dE00."""
    data = np.loadtxt(SHARMA_FILE)
    assert data.shape == (34, 7), f"unexpected Sharma data shape {data.shape}"
    return data


SHARMA = load_sharma_pairs()


def test_tc_ci_00_sharma_file_is_unchanged():
    """TC-CI-00: the reference file matches the SHA-256 recorded at download time."""
    assert hashlib.sha256(SHARMA_FILE.read_bytes()).hexdigest() == SHARMA_SHA256


@pytest.mark.parametrize("row", range(34), ids=lambda i: f"pair{i + 1:02d}")
def test_tc_ci_01_ciede2000_matches_sharma(row):
    """TC-CI-01: CIEDE2000 equals the published value for each of the 34 pairs (4 d.p.)."""
    L1, a1, b1, L2, a2, b2, expected = SHARMA[row]
    result = ciede2000([L1, a1, b1], [L2, a2, b2])
    assert result == pytest.approx(expected, abs=1e-4)


def test_tc_ci_02_ciede2000_is_symmetric():
    """TC-CI-02: dE(A, B) == dE(B, A) for all published pairs."""
    lab1, lab2 = SHARMA[:, 0:3], SHARMA[:, 3:6]
    np.testing.assert_allclose(ciede2000(lab1, lab2), ciede2000(lab2, lab1), atol=1e-9)


def test_tc_ci_03_identical_colours_give_zero():
    """TC-CI-03: a colour compared with itself has difference 0."""
    lab = np.vstack([SHARMA[:, 0:3], [[0, 0, 0], [100, 0, 0]]])
    np.testing.assert_allclose(ciede2000(lab, lab), 0.0, atol=1e-12)


def test_tc_ci_04_vectorised_matches_one_by_one():
    """TC-CI-04: comparing one colour with many at once gives the same as a loop."""
    refs = SHARMA[:, 3:6]
    one = SHARMA[0, 0:3]
    batch = ciede2000(one, refs)
    loop = np.array([ciede2000(one, r) for r in refs])
    np.testing.assert_allclose(batch, loop, atol=1e-12)


def test_tc_ci_05_white_and_black_lab():
    """TC-CI-05: sRGB white -> L=100, a=b=0; black -> L=a=b=0 (true by definition)."""
    np.testing.assert_allclose(srgb8_to_lab([255, 255, 255]), [100, 0, 0], atol=1e-9)
    np.testing.assert_allclose(srgb8_to_lab([0, 0, 0]), [0, 0, 0], atol=1e-9)


def test_tc_ci_06_lab_matches_opencv():
    """TC-CI-06: our sRGB->Lab agrees with OpenCV's independent implementation.

    OpenCV needs float32 in [0, 1] to return true Lab ranges (with uint8 input it returns
    L*, a* and b* rescaled to 0-255).

    Why the limit is 0.5 (see docs/dev-log.md, Phase 1 Step 1):
    - Correct code differs from OpenCV by up to 0.29 dE00. The difference comes from the
      gamma step (greys differ too); the matrices agree to 0.0003 in XYZ. A third
      implementation (LittleCMS via Pillow) agrees with ours slightly better than with OpenCV.
    - Realistic bugs give 4.4 (one matrix typo), 4.8 (gamma 2.2) and 16.2 (D50 white),
      so 0.5 still catches them with a wide margin, and 0.5 is below a visible difference (~1).
    """
    levels = np.linspace(0, 255, 18).round()  # 18^3 = 5832 colours across the RGB cube
    grid = np.stack(np.meshgrid(levels, levels, levels, indexing="ij"), axis=-1).reshape(-1, 3)
    ours = srgb8_to_lab(grid)
    rgb_f32 = (grid / 255.0).astype(np.float32).reshape(1, -1, 3)
    theirs = cv2.cvtColor(rgb_f32, cv2.COLOR_RGB2Lab).reshape(-1, 3).astype(np.float64)

    diff_de = ciede2000(ours, theirs)
    print(f"\nLab vs OpenCV: max |dLab| = {np.abs(ours - theirs).max():.4f}, max dE00 = {diff_de.max():.4f}")
    assert diff_de.max() < 0.5


def test_tc_ci_07_greys_are_neutral():
    """TC-CI-07: every grey (R=G=B) has a = b = 0 and chroma 0."""
    greys = np.repeat(np.arange(256)[:, None], 3, axis=1)
    lch = lab_to_lch(srgb8_to_lab(greys))
    np.testing.assert_allclose(lch[:, 1], 0.0, atol=1e-9)


def test_tc_ci_08_linear_round_trip():
    """TC-CI-08: sRGB -> linear -> sRGB returns the original values."""
    x = np.linspace(0, 1, 1001)
    np.testing.assert_allclose(linear_to_srgb(srgb_to_linear(x)), x, atol=1e-12)


def test_tc_ci_09_lch_hue_range():
    """TC-CI-09: LCh hue is always in [0, 360) and chroma is never negative."""
    rng = np.random.default_rng(42)
    lch = lab_to_lch(srgb_to_lab(rng.random((1000, 3))))
    assert (lch[:, 1] >= 0).all()
    assert ((lch[:, 2] >= 0) & (lch[:, 2] < 360)).all()
