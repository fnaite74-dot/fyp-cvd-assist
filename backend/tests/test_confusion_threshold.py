"""Confusion threshold tests (Phase 3, Step 2)."""

import hashlib
import json
import math
from itertools import combinations

from app.config import DATA_DIR
from app.services.charts.confusion import ORIGINAL_MIN_DE00, SIMULATED_MAX_DE00, pair_check
from app.services.color_id.color_space import lab_to_lch, srgb8_to_lab
from app.services.cvd_simulation import CVD_TYPES

OKABE_ITO = DATA_DIR / "okabe_ito" / "okabe_ito.json"
OKABE_ITO_SHA256 = "009951528d49949eb8f7d5e1378cededf9409c223c8c001269115ac7471b9666"


def chromatic_okabe_ito():
    pal = json.loads(OKABE_ITO.read_text(encoding="utf-8"))
    return [p["rgb"] for p in pal if lab_to_lch(srgb8_to_lab(p["rgb"]))[1] >= 9]


def test_tc_ch_06_okabe_ito_file_unchanged():
    """TC-CH-06: the Okabe-Ito values file matches its recorded SHA-256 and has 8 colours (7 chromatic)."""
    assert hashlib.sha256(OKABE_ITO.read_bytes()).hexdigest() == OKABE_ITO_SHA256
    assert len(json.loads(OKABE_ITO.read_text(encoding="utf-8"))) == 8
    assert len(chromatic_okabe_ito()) == 7


def test_tc_ch_07_threshold_follows_the_rule():
    """TC-CH-07: applying the notebook's pre-written rule to the Okabe-Ito data gives the threshold in the code."""
    pairs = [(a, b) for a, b in combinations(chromatic_okabe_ito(), 2)
             if pair_check(a, b, "deutan")["original_de00"] >= ORIGINAL_MIN_DE00]
    minima = {t: min(pair_check(a, b, t)["simulated_de00"] for a, b in pairs) for t in CVD_TYPES}
    tritan_very_low = minima["tritan"] < minima["protan"] and minima["tritan"] < minima["deutan"]
    used = ["protan", "deutan"] if tritan_very_low else list(CVD_TYPES)
    assert math.ceil(min(minima[t] for t in used)) - 1 == SIMULATED_MAX_DE00


def test_tc_ch_08_okabe_ito_raises_no_flags():
    """TC-CH-08: no pair of the chromatic Okabe-Ito colours is flagged for any CVD type."""
    for a, b in combinations(chromatic_okabe_ito(), 2):
        for t in CVD_TYPES:
            assert not pair_check(a, b, t)["flagged"], (a, b, t)


def test_tc_ch_09_red_green_pair_flagged_for_deutan_only():
    """TC-CH-09: red/green pair (TC-CV-05) -> flagged for deutan (simulated 1.3), not protan or tritan."""
    red, green = [200, 60, 50], [90, 140, 40]
    assert [t for t in CVD_TYPES if pair_check(red, green, t)["flagged"]] == ["deutan"]


def test_tc_ch_10_similar_original_colours_not_flagged():
    """TC-CH-10: two colours already similar in the original (< 20 dE00) are never flagged."""
    a, b = [0, 114, 178], [10, 120, 185]
    for t in CVD_TYPES:
        r = pair_check(a, b, t)
        assert r["original_de00"] < ORIGINAL_MIN_DE00 and not r["flagged"]
