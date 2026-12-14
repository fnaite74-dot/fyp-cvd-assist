"""Scoring of the short NON-DIAGNOSTIC screening (approved rules). Gives a POSSIBLE tendency only.

A plate is correct only if the shown digit is chosen; "I can't see a number" (None) is not correct.
A type is "low" if 1 of 3 or fewer of its plates are correct.
  either control plate wrong          -> inconclusive
  red-green low AND tritan low        -> mixed (treated as inconclusive)
  nothing low                         -> no tendency found
  tritan low only                     -> possible blue-yellow tendency (profile: tritan)
  protan and/or deutan low only       -> possible red-green tendency, no protan/deutan hint and
                                         no profile suggested: the user chooses protan or deutan
Measured limitation (dev-log): the protan and deutan plates do not separate the two types, so no
type hint is given (decided 2026-12-08, docs/ir-deviations.md #18).
"""

from app.services.screening.plates import plate_specs

DISCLAIMER = ("This is not a medical diagnosis. It is a short screening on an uncalibrated screen and can be "
              "wrong. If you have concerns about your colour vision, please see an eye-care professional.")
LIMITS = [
    "Screens differ in colour and brightness, and are not calibrated for this test.",
    "Night mode, blue-light filters or colour settings change how the plates look.",
    "The test cannot reliably tell protan (red-weak) and deutan (green-weak) apart.",
    "It is a short test (3 plates per type), so the result can be wrong in either direction.",
    "It has not been checked with people who have colour vision deficiency.",
]
TEXTS = {
    "inconclusive": ("The result is inconclusive: one or both control plates, which most people can read, were "
                     "not answered correctly. Check your screen brightness and colour settings and try again."),
    "mixed": ("The result is inconclusive: your answers showed difficulty on several different kinds of plates. "
              "Check your screen settings and try again."),
    "no_tendency": "This short test did not find a colour vision tendency.",
    "blue_yellow": "Your answers suggest a possible blue-yellow (tritan) colour vision tendency.",
    "red_green": ("Your answers suggest a possible red-green colour vision tendency. This test cannot tell "
                  "protan (red-weak) and deutan (green-weak) apart, so you can choose your profile yourself."),
}


def score(seed: int, answers: list[int | None]) -> dict:
    specs = plate_specs(seed)
    if len(answers) != len(specs):
        raise ValueError(f"expected {len(specs)} answers")
    correct = {t: 0 for t in ("control", "protan", "deutan", "tritan")}
    for spec, ans in zip(specs, answers):
        if ans is not None and ans == spec["digit"]:
            correct[spec["type"]] += 1
    low = {t: correct[t] <= 1 for t in ("protan", "deutan", "tritan")}
    red_green = low["protan"] or low["deutan"]

    profile = None
    if correct["control"] < 2:
        outcome = "inconclusive"
    elif red_green and low["tritan"]:
        outcome = "mixed"
    elif not red_green and not low["tritan"]:
        outcome, profile = "no_tendency", "none"
    elif low["tritan"]:
        outcome, profile = "blue_yellow", "tritan"
    else:
        outcome = "red_green"  # no profile suggested: protan and deutan are not separated (measured)
    return {
        "outcome": outcome,
        "text": TEXTS[outcome],
        "suggested_profile": profile,  # None = no suggestion (the user may set or skip it)
        "correct": {"control": f"{correct['control']}/2", "protan": f"{correct['protan']}/3",
                    "deutan": f"{correct['deutan']}/3", "tritan": f"{correct['tritan']}/3"},
        "disclaimer": DISCLAIMER,
        "limits": LIMITS,
    }
