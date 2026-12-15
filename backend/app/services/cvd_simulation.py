"""Colour vision deficiency (CVD) simulation, Machado, Oliveira and Fernandes (2009).

The matrices are Table 1 from the authors' page, extracted unchanged into
data/machado2009/machado2009_matrices.json (source and SHA-256 in SOURCE.md).
They exist for severities 0.0, 0.1, ..., 1.0 only. By project decision there is NO
interpolation: any other severity is rejected.

Matrices are applied in LINEAR RGB, not gamma-encoded sRGB: sRGB -> linear -> matrix -> clip -> sRGB.
The authors' page does not state linear vs gamma-encoded RGB; linear is this project's choice.

This simulates how colours may look; it is an assistive aid, not a diagnosis.
"""

import json
from functools import lru_cache

import numpy as np

from app.config import DATA_DIR
from app.services.color_id.color_space import linear_to_srgb, srgb_to_linear

MATRICES_JSON = DATA_DIR / "machado2009" / "machado2009_matrices.json"
CVD_TYPES = ("protan", "deutan", "tritan")
SEVERITIES = tuple(f"{i / 10:.1f}" for i in range(11))


@lru_cache(maxsize=1)
def _matrices() -> dict:
    return json.loads(MATRICES_JSON.read_text(encoding="utf-8"))


def get_matrix(cvd_type: str, severity: float) -> np.ndarray:
    """The published 3x3 matrix. Severity must be one of 0.0, 0.1, ..., 1.0."""
    if cvd_type not in CVD_TYPES:
        raise ValueError(f"unknown CVD type {cvd_type!r}; expected one of {CVD_TYPES}")
    key = f"{severity:.1f}"
    # Reject e.g. 0.85 (it would round to "0.8" or "0.9"); only exact 0.1 steps are published.
    if key not in SEVERITIES or abs(float(key) - severity) > 1e-9:
        raise ValueError(f"severity {severity} not published; use 0.0, 0.1, ..., 1.0")
    return np.array(_matrices()[cvd_type][key], dtype=np.float64)


def simulate_srgb8(rgb8: np.ndarray, cvd_type: str, severity: float = 1.0) -> np.ndarray:
    """8-bit sRGB (..., 3) -> simulated 8-bit sRGB (..., 3), same shape."""
    m = get_matrix(cvd_type, severity)
    lin = srgb_to_linear(np.asarray(rgb8, dtype=np.float64) / 255.0)
    # Out-of-range results (the matrices can push a channel below 0 or above 1) are clipped
    # to what a screen can show.
    sim = np.clip(lin @ m.T, 0.0, 1.0)
    return np.rint(linear_to_srgb(sim) * 255).astype(np.uint8)
