"""Map/chart check: palette -> flagged colour pairs (all 3 CVD types) -> fixed-text suggestions.

Suggestions are fixed sentences (approved plan); no claim is made about how well they work.
"""

from itertools import combinations

from app.services.charts.confusion import pair_check
from app.services.charts.palette import chart_palette
from app.services.cvd_simulation import CVD_TYPES

SUGGESTIONS = [
    "Add direct labels to the lines, bars or areas instead of relying on a colour legend.",
    "Use different patterns, line styles (solid, dashed, dotted) or marker shapes as well as colours.",
    "Make one colour of each flagged pair clearly lighter or darker than the other.",
]
NO_FLAGS = "No colour pairs were flagged by this check. This does not guarantee the chart is readable for everyone."


def check_chart(image) -> dict:
    palette = chart_palette(image)  # exact counting; K-Means fallback only for gradient charts
    colours = palette["colours"]
    pairs = []
    for a, b in combinations(colours, 2):
        results = {t: pair_check(a["rgb"], b["rgb"], t) for t in CVD_TYPES}
        flagged_for = [t for t in CVD_TYPES if results[t]["flagged"]]
        if not flagged_for:
            continue
        pairs.append({
            "a": {k: a[k] for k in ("name", "family", "hex", "rgb")},
            "b": {k: b[k] for k in ("name", "family", "hex", "rgb")},
            "original_de00": round(results[CVD_TYPES[0]]["original_de00"], 1),
            "simulated_de00": {t: round(results[t]["simulated_de00"], 1) for t in CVD_TYPES},
            "flagged_for": flagged_for,
        })
    # Most confusing pair first (smallest simulated difference in any type).
    pairs.sort(key=lambda p: min(p["simulated_de00"].values()))
    return {
        "colours": colours,
        "pairs": pairs,
        "suggestions": SUGGESTIONS if pairs else [],
        "message": None if pairs else NO_FLAGS,
        "pixels_analysed": palette["pixels_analysed"],
        "palette_method": palette["method"],  # "exact" or "approximate_gradient"
    }
