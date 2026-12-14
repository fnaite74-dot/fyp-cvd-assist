"""Labelling kit tests (Phase 1, Step 6b). IDs map to the report test table (EV = evaluation)."""

import csv
from collections import Counter

from app.config import BACKEND_DIR
from app.services.color_id.families import NEUTRAL_CHROMA
from scripts.make_labelling_kit import CHROMA_BANDS, HUE_SECTORS, LIGHTNESS_BANDS, make_patches

KIT = BACKEND_DIR.parent / "docs" / "labelling"


def committed_patches() -> list[dict]:
    with open(KIT / "patches.csv", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_tc_ev_01_patches_reproducible():
    """TC-EV-01: running the generator again (fixed seed) gives exactly the committed patches.csv."""
    fresh = [{k: str(v) for k, v in p.items()} for p in make_patches()]
    assert fresh == committed_patches()


def test_tc_ev_02_patch_design():
    """TC-EV-02: 60 patches, IDs P01-P60, every hue/lightness/chroma cell once, 6 neutrals."""
    patches = committed_patches()
    assert [p["patch_id"] for p in patches] == [f"P{i:02d}" for i in range(1, 61)]
    strata = Counter(p["stratum"] for p in patches)
    assert len(strata) == len(HUE_SECTORS) * len(LIGHTNESS_BANDS) * len(CHROMA_BANDS) + 6
    assert set(strata.values()) == {1}
    assert sum(s.startswith("neutral") for s in strata) == 6


def test_tc_ev_03_neutral_and_chromatic_are_distinct():
    """TC-EV-03: neutral patches have C* < 3; every chromatic patch is above the neutral limit."""
    for p in committed_patches():
        if p["stratum"].startswith("neutral"):
            assert float(p["C"]) < 3, p
        else:
            assert float(p["C"]) > NEUTRAL_CHROMA, p


def test_tc_ev_04_viewer_hides_names_and_codes():
    """TC-EV-04: the labellers' viewer contains patch IDs but no colour names or HEX shown as text."""
    page = (KIT / "patches.html").read_text(encoding="utf-8")
    body = page.split("<body>")[1].split("<script>")[0]  # the visible part of the page
    assert "#" not in body
    for word in ["red", "green", "blue", "yellow", "purple", "pink", "brown", "orange"]:
        assert word not in body.lower()
