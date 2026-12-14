"""Flag colour pairs in a map or chart that may look too similar for people with CVD.

Rule (notebooks/03_confusion_threshold.ipynb, written before the results):
a pair is flagged for a CVD type when the original difference is >= ORIGINAL_MIN_DE00
(clearly different colours) and the simulated difference (Machado 2009, severity 1.0)
is < SIMULATED_MAX_DE00.

SIMULATED_MAX_DE00 = largest whole number below the smallest simulated difference among the
chromatic Okabe-Ito pairs (protan and deutan; tritan was "very low" by the pre-stated definition),
so the published CVD-friendly palette raises no flags. Both values are PROVISIONAL.
This is an assistive check, not a guarantee that a chart is readable for everyone.
"""

import numpy as np

from app.services.color_id.ciede2000 import ciede2000
from app.services.color_id.color_space import srgb8_to_lab
from app.services.cvd_simulation import simulate_srgb8

ORIGINAL_MIN_DE00 = 20.0  # PROVISIONAL
SIMULATED_MAX_DE00 = 11.0  # PROVISIONAL, from notebook 03 (Okabe-Ito deutan minimum 11.52)
SEVERITY = 1.0  # approved: full severity only


def pair_check(rgb_a, rgb_b, cvd_type: str) -> dict:
    """Original and simulated dE00 of a colour pair, and whether it is flagged for this CVD type."""
    original = float(ciede2000(srgb8_to_lab(rgb_a), srgb8_to_lab(rgb_b)))
    sa = simulate_srgb8(np.array(rgb_a), cvd_type, SEVERITY)
    sb = simulate_srgb8(np.array(rgb_b), cvd_type, SEVERITY)
    simulated = float(ciede2000(srgb8_to_lab(sa), srgb8_to_lab(sb)))
    return {"original_de00": original, "simulated_de00": simulated,
            "flagged": original >= ORIGINAL_MIN_DE00 and simulated < SIMULATED_MAX_DE00}
