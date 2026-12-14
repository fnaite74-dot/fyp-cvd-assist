"""Basic colour family ("a shade of red") for any Lab colour.

Method (Phase 1 decision 4a, revised in Step 2):
- Examples: every cleaned XKCD colour whose name contains exactly one of the 11 basic
  terms, e.g. "light blue" -> blue, "racing green" -> green (487 examples).
- A colour's family is the basic word of its nearest example (CIEDE2000).
- Neutral rule: if chroma C* < NEUTRAL_CHROMA, only black/white/grey examples are allowed.

Why examples instead of one reference colour per term: with a single saturated colour per
family, mid-chroma colours were almost equally far from several families ("dark gold" came
out grey) and light/dark colours drifted to white/black. Agreement with name words rose from
71.7% to 91.6% (leave-one-out). See docs/dev-log.md. That figure was used to CHOOSE the method;
it is not the system's accuracy.

Why 9.0 for the neutral rule: in the XKCD survey, every colour with C* <= 8.4 has a neutral
name except "very light pink" (4.0); names with a hue word start at C* 10.6. Heuristic.
"""

import re

import numpy as np

from app.services.color_id.ciede2000 import ciede2000
from app.services.color_id.color_space import lab_to_lch

BASIC_TERMS = ["black", "white", "grey", "red", "orange", "yellow", "green", "blue", "purple", "pink", "brown"]
NEUTRAL_TERMS = ["black", "white", "grey"]
NEUTRAL_CHROMA = 9.0


def basic_word(name: str) -> str | None:
    """The basic term in a colour name if there is exactly one ("dark green" -> green), else None.

    Whole words only: "lightblue" or "greenish" do not count, and "blue green" has two terms.
    """
    terms = {w for w in re.findall(r"[a-z]+", name.lower()) if w in BASIC_TERMS}
    return terms.pop() if len(terms) == 1 else None


def family_examples(colours: list[dict]) -> tuple[np.ndarray, np.ndarray]:
    """From [{'name', 'lab'}, ...] return (example Lab (E, 3), example family (E,))."""
    examples = [(c["lab"], basic_word(c["name"])) for c in colours if basic_word(c["name"])]
    lab = np.array([e[0] for e in examples], dtype=np.float64)
    fam = np.array([e[1] for e in examples])
    return lab, fam


def family_distances(lab: np.ndarray, ex_lab: np.ndarray, ex_fam: np.ndarray, exclude_self: bool = False) -> np.ndarray:
    """(N, 11) distance from each colour to the nearest allowed example of each family (inf if none)."""
    lab = np.atleast_2d(np.asarray(lab, dtype=np.float64))
    d = ciede2000(lab[:, None, :], ex_lab[None, :, :])  # (N, E)
    if exclude_self:  # leave-one-out scoring: lab must be the examples themselves
        np.fill_diagonal(d, np.inf)

    # Neutral colours may only use black / white / grey examples.
    is_neutral = lab_to_lch(lab)[:, 1] < NEUTRAL_CHROMA
    d[np.ix_(is_neutral, ~np.isin(ex_fam, NEUTRAL_TERMS))] = np.inf

    return np.stack([d[:, ex_fam == t].min(axis=1) for t in BASIC_TERMS], axis=1)


def assign_families(lab, ex_lab, ex_fam, exclude_self: bool = False) -> tuple[np.ndarray, np.ndarray]:
    """Return (family (N,), gap (N,)). gap = distance to 2nd-closest family minus closest;
    a small gap means the colour is borderline between two families."""
    fd = family_distances(lab, ex_lab, ex_fam, exclude_self)
    order = np.argsort(fd, axis=1)
    rows = np.arange(len(fd))
    gap = fd[rows, order[:, 1]] - fd[rows, order[:, 0]]
    return np.array(BASIC_TERMS)[order[:, 0]], gap


def leave_one_out_agreement(ex_lab: np.ndarray, ex_fam: np.ndarray) -> float:
    """Share of examples whose family, predicted WITHOUT themselves, equals their name word.
    Used only to choose the method; it is not the system's accuracy."""
    pred, _ = assign_families(ex_lab, ex_lab, ex_fam, exclude_self=True)
    return float((pred == ex_fam).mean())
