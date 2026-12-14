"""Colour dataset tests (Phase 1, Step 2). IDs map to the report test table."""

import csv
import hashlib
import json
import re

import numpy as np

from app.config import DATA_DIR
from app.services.color_id.color_space import srgb8_to_lab
import pytest

from app.services.color_id.families import BASIC_TERMS, NEUTRAL_TERMS, assign_families, family_examples
from app.services.color_id.xkcd import XKCD_RAW, XKCD_RAW_SHA256, hex_to_rgb, read_raw_xkcd
from scripts.build_color_dataset import build
from scripts.xkcd_candidates import KEYWORDS

COLOURS = json.loads((DATA_DIR / "colors.json").read_text(encoding="utf-8"))
with open(DATA_DIR / "xkcd" / "cleaning_decisions.csv", newline="", encoding="utf-8") as f:
    DECISIONS = list(csv.DictReader(f))


def test_tc_ci_10_raw_xkcd_unchanged():
    """TC-CI-10: raw XKCD file matches its recorded SHA-256 and has 949 colours."""
    assert hashlib.sha256(XKCD_RAW.read_bytes()).hexdigest() == XKCD_RAW_SHA256
    assert len(read_raw_xkcd()) == 949


def test_tc_ci_11_decisions_applied():
    """TC-CI-11: 43 dropped names are gone, 2 renamed names keep their HEX, 906 remain."""
    by_name = {c["name"]: c for c in COLOURS}
    drops = [d for d in DECISIONS if d["action"] == "drop"]
    renames = [d for d in DECISIONS if d["action"] == "rename"]
    assert (len(drops), len(renames)) == (43, 2)  # 42 crude/judgemental + "pale grey"
    assert all(d["original_name"] not in by_name for d in DECISIONS)
    for d in renames:
        assert by_name[d["new_name"]]["hex"] == d["hex"]
    assert len(COLOURS) == 949 - 43


def test_tc_ci_12_no_flagged_words_remain():
    """TC-CI-12: no crude, judgemental or skin-tone keyword appears in any kept name."""
    banned = {w for words in KEYWORDS.values() for w in words}
    for c in COLOURS:
        assert not set(re.findall(r"[a-z]+", c["name"])) & banned, c["name"]


def test_tc_ci_13_entries_are_valid():
    """TC-CI-13: names are unique, HEX is valid and RGB/Lab agree with the HEX."""
    assert len({c["name"] for c in COLOURS}) == len(COLOURS)
    for c in COLOURS:
        assert re.fullmatch(r"#[0-9a-f]{6}", c["hex"])
        assert tuple(c["rgb"]) == hex_to_rgb(c["hex"])
        np.testing.assert_allclose(c["lab"], srgb8_to_lab(c["rgb"]), atol=1e-3)


def test_tc_ci_14_dataset_is_reproducible():
    """TC-CI-14: colors.json is exactly what the build script produces now."""
    assert build() == COLOURS


def test_tc_ci_15_every_colour_has_a_basic_family():
    """TC-CI-15: every family is one of the 11 basic terms; each basic term maps to itself."""
    assert {c["family"] for c in COLOURS} <= set(BASIC_TERMS)
    by_name = {c["name"]: c for c in COLOURS}
    for term in BASIC_TERMS:
        assert by_name[term]["family"] == term


def test_tc_ci_16_pure_greys_are_neutral():
    """TC-CI-16: every R=G=B colour (0..255) is black, white or grey."""
    greys = np.repeat(np.arange(256)[:, None], 3, axis=1)
    families, _ = assign_families(srgb8_to_lab(greys), *family_examples(COLOURS))
    assert set(families) <= set(NEUTRAL_TERMS)


@pytest.mark.parametrize(
    "name, expected",
    [("dark gold", "brown"), ("lightblue", "blue"), ("cloudy blue", "blue"), ("pale pink", "pink")],
)
def test_tc_ci_17_known_family_errors_fixed(name, expected):
    """TC-CI-17: colours the single-reference method got wrong now get a sensible family."""
    by_name = {c["name"]: c for c in COLOURS}
    assert by_name[name]["family"] == expected


def test_tc_ci_29_name_and_family_never_contradict():
    """TC-CI-29: if a name contains basic colour words, its family is one of those words."""
    for c in COLOURS:
        words = set(re.findall(r"[a-z]+", c["name"])) & set(BASIC_TERMS)
        if words:
            assert c["family"] in words, f"{c['name']} -> {c['family']}"


HUE_TERMS = set(BASIC_TERMS) - set(NEUTRAL_TERMS)


def test_tc_ci_30_pure_greys_get_neutral_names():
    """TC-CI-30: none of the 256 greys (R=G=B) gets a hue family or a name with a hue word."""
    from app.services.color_id.naming import describe_rgb

    for v in range(256):
        info = describe_rgb([v, v, v])
        assert info["family"] in NEUTRAL_TERMS, f"grey {v}: {info['name']} -> {info['family']}"
        assert not set(re.findall(r"[a-z]+", info["name"])) & HUE_TERMS, f"grey {v}: {info['name']}"
