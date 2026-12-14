"""CVD simulation tests (Machado et al. 2009). IDs map to the report test table (CV = CVD simulation)."""

import hashlib
import json

import numpy as np
import pytest

from app.config import DATA_DIR
from app.services.color_id.ciede2000 import ciede2000
from app.services.color_id.color_space import srgb8_to_lab
from app.services.cvd_simulation import CVD_TYPES, MATRICES_JSON, SEVERITIES, get_matrix, simulate_srgb8

MATRICES_SHA256 = "62d71590da14962f660e4ac41ca0d6aaf456e18efd383444ad0d8ebd325451aa"  # LF line endings
RAW_PAGE = DATA_DIR / "machado2009" / "raw" / "CVD_Simulation.html"


def de(a, b) -> float:
    return float(ciede2000(srgb8_to_lab(a), srgb8_to_lab(b)))


def test_tc_cv_01_matrices_file_unchanged_and_complete():
    """TC-CV-01: the extracted JSON matches its recorded SHA-256 and has 3 types x 11 severities of 3x3."""
    assert hashlib.sha256(MATRICES_JSON.read_bytes()).hexdigest() == MATRICES_SHA256
    data = json.loads(MATRICES_JSON.read_text(encoding="utf-8"))
    assert sorted(data) == sorted(CVD_TYPES)
    for t in CVD_TYPES:
        assert list(data[t]) == list(SEVERITIES)
        assert all(np.array(m).shape == (3, 3) for m in data[t].values())


@pytest.mark.skipif(not RAW_PAGE.exists(), reason="raw authors' page is kept locally only (no licence)")
def test_tc_cv_02_extraction_reproduces_json():
    """TC-CV-02: extracting Table 1 from the downloaded page again gives exactly the committed JSON."""
    from scripts.extract_machado import extract

    assert extract() == json.loads(MATRICES_JSON.read_text(encoding="utf-8"))


def test_tc_cv_03_severity_zero_is_identity():
    """TC-CV-03: severity 0.0 is the identity matrix, so colours are unchanged."""
    rng = np.random.default_rng(0)
    colours = rng.integers(0, 256, (500, 3))
    for t in CVD_TYPES:
        np.testing.assert_allclose(get_matrix(t, 0.0), np.eye(3), atol=1e-6)
        np.testing.assert_array_equal(simulate_srgb8(colours, t, 0.0), colours)


def test_tc_cv_04_greys_and_white_unchanged():
    """TC-CV-04: every grey (R=G=B) stays the same grey at every severity (rows sum to 1)."""
    greys = np.repeat(np.arange(256)[:, None], 3, axis=1)
    for t in CVD_TYPES:
        for s in SEVERITIES:
            sim = simulate_srgb8(greys, t, float(s)).astype(int)
            assert np.abs(sim - greys).max() <= 1, (t, s)  # at most 1/255 from 6-decimal rounding


def test_tc_cv_05_red_green_pair_collapses_for_deutan_only():
    """TC-CV-05: a red/green pair of similar lightness (dE00 57.8) -> nearly identical for deutan,
    reduced for protan, still clearly different for tritan (measured 1.3 / 17.7 / 52.5)."""
    red, green = [200, 60, 50], [90, 140, 40]
    assert de(red, green) > 50
    sim = {t: de(simulate_srgb8(np.array(red), t), simulate_srgb8(np.array(green), t)) for t in CVD_TYPES}
    assert sim["deutan"] < 3
    assert sim["protan"] < 25
    assert sim["tritan"] > 45


def test_tc_cv_06_blue_green_pair_collapses_for_tritan_only():
    """TC-CV-06: a blue/green pair (dE00 42.6) -> much closer only for tritan (measured 13.0 vs 39-43)."""
    blue, green = [60, 120, 200], [60, 170, 120]
    sim = {t: de(simulate_srgb8(np.array(blue), t), simulate_srgb8(np.array(green), t)) for t in CVD_TYPES}
    assert sim["tritan"] < 20
    assert sim["protan"] > 35 and sim["deutan"] > 35


@pytest.mark.parametrize("cvd_type, severity", [("deutan", 0.85), ("deutan", 1.1), ("deutan", -0.1), ("achromat", 1.0)])
def test_tc_cv_07_invalid_inputs_rejected(cvd_type, severity):
    """TC-CV-07: a severity between published steps, outside 0-1, or an unknown type -> ValueError."""
    with pytest.raises(ValueError):
        get_matrix(cvd_type, severity)


def test_tc_cv_08_shape_and_range():
    """TC-CV-08: an image-shaped array keeps its shape and stays within 0-255 uint8."""
    img = np.random.default_rng(1).integers(0, 256, (20, 30, 3)).astype(np.uint8)
    for t in CVD_TYPES:
        out = simulate_srgb8(img, t, 1.0)
        assert out.shape == img.shape and out.dtype == np.uint8
