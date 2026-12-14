"""Chart palette extraction tests (Phase 3, Step 1). CH = chart check.

Charts are drawn with matplotlib (requirements-dev.txt); these tests are skipped without it.
Known limitation (dev-log, not asserted): 1 px lines and line charts saved as JPEG are not found.
"""

import sys
from pathlib import Path

import numpy as np

from app.services.charts.palette import extract_chart_palette
from app.services.color_id.ciede2000 import ciede2000
from app.services.color_id.color_space import srgb8_to_lab

sys.path.insert(0, str(Path(__file__).parent))
from synthetic_charts import bar_chart, line_chart, to_jpeg  # noqa: E402

SERIES = [(213, 94, 0), (0, 114, 178), (0, 158, 115), (230, 159, 0), (204, 121, 167)]


def matches(result, truth, tol=2.0):
    """(true colours found within tol dE00, found colours that are not a true series colour)."""
    found = [c["rgb"] for c in result["colours"]]
    hit = sum(1 for t in truth if found and min(float(ciede2000(srgb8_to_lab(t), srgb8_to_lab(f))) for f in found) < tol)
    extra = sum(1 for f in found if min(float(ciede2000(srgb8_to_lab(f), srgb8_to_lab(t))) for t in truth) >= tol)
    return hit, extra


def test_tc_ch_01_bar_chart_png_and_jpeg():
    """TC-CH-01: bar chart with 5 series colours (PNG and JPEG q90) -> all 5 found, nothing extra."""
    png = bar_chart(SERIES)
    for img in (png, to_jpeg(png)):
        assert matches(extract_chart_palette(img), SERIES) == (5, 0)


def test_tc_ch_02_line_chart_png_lines_2px_and_wider():
    """TC-CH-02: PNG line chart with 4 series, line width 2 and 3 px -> all 4 found, nothing extra."""
    for lw in (2.0, 3.0):
        assert matches(extract_chart_palette(line_chart(SERIES[:4], lw)), SERIES[:4]) == (4, 0), lw


def test_tc_ch_03_neutrals_left_out():
    """TC-CH-03: a chart drawn only in black, greys and white -> no colours reported."""
    greys = [(0, 0, 0), (90, 90, 90), (160, 160, 160)]
    assert extract_chart_palette(bar_chart(greys))["colours"] == []


def test_tc_ch_04_transparent_pixels_ignored():
    """TC-CH-04: a transparent half with a colour in it is not counted."""
    img = np.zeros((100, 200, 4), np.uint8)
    img[:, :100] = (213, 94, 0, 255)
    img[:, 100:] = (0, 114, 178, 0)  # fully transparent blue
    r = extract_chart_palette(img)
    assert [c["rgb"] for c in r["colours"]] == [[213, 94, 0]]
    assert r["pixels_analysed"] == 100 * 100


def test_tc_ch_05_exact_colours_and_names():
    """TC-CH-05: flat colours are reported exactly (HEX equals the drawn colour) with a name and family."""
    r = extract_chart_palette(bar_chart(SERIES[:3]))
    assert sorted(c["hex"] for c in r["colours"]) == sorted("#{:02x}{:02x}{:02x}".format(*c) for c in SERIES[:3])
    assert all(c["name"] and c["family"] for c in r["colours"])
