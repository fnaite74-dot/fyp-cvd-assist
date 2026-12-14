"""Screening tests (Phase 4, non-diagnostic). SC = screening."""

import builtins
import io
import re
import tempfile
import time

import numpy as np
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.db.models import Base
from app.db.session import get_db
from app.main import app
from app.services.color_id.ciede2000 import ciede2000
from app.services.color_id.color_space import srgb8_to_lab
from app.services.cvd_simulation import CVD_TYPES, simulate_srgb8
from app.services.screening.plates import PLATE_TYPES, colour_pairs, plate_dots, plate_specs
from app.services.screening.scoring import DISCLAIMER, LIMITS, TEXTS, score


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def de(a, b, t=None) -> float:
    if t:
        a, b = simulate_srgb8(np.array(a), t), simulate_srgb8(np.array(b), t)
    return float(ciede2000(srgb8_to_lab(a), srgb8_to_lab(b)))


def answers_for(seed, wrong_types=(), cant_see_types=()):
    """Correct answers, except plates of the given types (wrong digit, or 'can't see')."""
    out = []
    for s in plate_specs(seed):
        if s["type"] in wrong_types:
            out.append(2 if s["digit"] != 2 else 3)
        elif s["type"] in cant_see_types:
            out.append(None)
        else:
            out.append(s["digit"])
    return out


def test_tc_sc_01_plates_reproducible_and_composition():
    """TC-SC-01: same seed -> same 11 plates; 2 control + 3 protan + 3 deutan + 3 tritan; digits 2-9."""
    a, b = plate_specs(42), plate_specs(42)
    assert a == b and len(a) == 11
    assert sorted(s["type"] for s in a) == sorted(PLATE_TYPES)
    assert all(2 <= s["digit"] <= 9 for s in a)
    assert plate_specs(43) != a


def test_tc_sc_02_type_pairs_confuse_only_by_simulation():
    """TC-SC-02: each type pair has equal lightness (|dL*| < 1), original >= 20 and simulated (own type) < 11."""
    for t in CVD_TYPES:
        for f, b in colour_pairs()[t]:
            assert abs(float(srgb8_to_lab(f)[0] - srgb8_to_lab(b)[0])) < 1
            assert de(f, b) >= 20 and de(f, b, t) < 11, (t, f, b)


def test_tc_sc_03_control_pairs_readable_for_all_types():
    """TC-SC-03: control pairs stay >= 20 dE00 apart under protan, deutan and tritan simulation."""
    for f, b in colour_pairs()["control"]:
        assert all(de(f, b, t) >= 20 for t in CVD_TYPES)


def test_tc_sc_04_digit_not_readable_from_lightness_alone():
    """TC-SC-04: on every type plate (20 tests), the best single light/dark threshold separates digit dots
    from background dots with balanced accuracy <= 0.60 (0.5 = chance)."""
    worst = 0.0
    for seed in range(20):
        for s in plate_specs(seed):
            if s["type"] == "control":
                continue
            dots = plate_dots(s)
            L, y = srgb8_to_lab(dots["rgb"])[:, 0], dots["is_figure"]
            for thr in np.unique(np.round(L, 1)):
                for pred in (L > thr, L <= thr):
                    worst = max(worst, 0.5 * (pred[y].mean() + (~pred[~y]).mean()))
    print(f"\nhighest lightness-only balanced accuracy: {worst:.3f}")
    assert worst <= 0.60


@pytest.mark.parametrize("wrong, cant_see, expected, profile", [
    ((), (), "no_tendency", "none"),
    (("control",), (), "inconclusive", None),
    ((), ("tritan",), "blue_yellow", "tritan"),
    (("protan",), (), "red_green", None),  # no protan/deutan hint (not separated, ir-deviations #18)
    ((), ("deutan",), "red_green", None),
    (("protan", "deutan"), (), "red_green", None),
    (("deutan",), ("tritan",), "mixed", None),
])
def test_tc_sc_05_scoring_rules(wrong, cant_see, expected, profile):
    """TC-SC-05: each approved scoring rule gives its outcome and suggested profile ('can't see' = not correct)."""
    r = score(7, answers_for(7, wrong, cant_see))
    assert (r["outcome"], r["suggested_profile"]) == (expected, profile)


def test_tc_sc_06_one_wrong_per_type_is_not_low():
    """TC-SC-06: 2 of 3 correct for a type is not 'low' (only 1 of 3 or fewer is)."""
    specs = plate_specs(9)
    ans = [s["digit"] for s in specs]
    first_protan = next(i for i, s in enumerate(specs) if s["type"] == "protan")
    ans[first_protan] = None
    assert score(9, ans)["outcome"] == "no_tendency"


def test_tc_sc_07_wording_never_claims_a_diagnosis():
    """TC-SC-07: every outcome carries the disclaimer and eye-care advice; no text claims a condition
    ('you have a/an ... deficiency', 'you have protan/deutan/tritan', 'diagnosed'); 'diagnosis' appears
    only in 'not a medical diagnosis'."""
    texts = list(TEXTS.values()) + LIMITS + [DISCLAIMER]
    for wrong, cant in [((), ()), (("control",), ()), ((), ("tritan",)), (("protan",), ()), (("protan", "deutan"), ())]:
        r = score(3, answers_for(3, wrong, cant))
        assert r["disclaimer"] == DISCLAIMER and "eye-care professional" in r["disclaimer"]
        texts.append(r["text"])
    for t in texts:
        low = t.lower()
        # "If you have concerns..." in the approved disclaimer is fine; claiming a condition is not.
        assert not re.search(r"you have (a |an )?(colou?r|red|blue|green|protan|deutan|tritan|cvd|deficien)", low), t
        assert "diagnosed" not in low
        assert low.replace("not a medical diagnosis", "").count("diagnos") == 0, t


def test_tc_sc_08_endpoints(client):
    """TC-SC-08: start -> 11 PNG data URLs and no digits in the reply; score -> outcome; wrong length -> 422."""
    r = client.post("/api/screening/start")
    assert r.status_code == 200
    body = r.json()
    assert len(body["plates"]) == 11 and all(p["image"].startswith("data:image/png;base64,") for p in body["plates"])
    assert "digit" not in str({k: v for k, v in body.items() if k != "plates"}) and all(set(p) == {"index", "image"} for p in body["plates"])
    ans = answers_for(body["seed"])
    s = client.post("/api/screening/score", json={"seed": body["seed"], "answers": ans})
    assert s.status_code == 200 and s.json()["outcome"] == "no_tendency"
    assert client.post("/api/screening/score", json={"seed": body["seed"], "answers": ans[:5]}).status_code == 422
    assert client.post("/api/screening/score", json={"seed": body["seed"], "answers": [1] * 11}).status_code == 422


def test_tc_sc_09_nothing_written_to_disk(client, monkeypatch):
    """TC-SC-09: generating plates and scoring opens no file for writing and creates no temporary file."""
    real_open = builtins.open

    def guarded_open(file, mode="r", *args, **kwargs):
        if any(m in mode for m in "wax+"):
            raise AssertionError(f"file opened for writing: {file}")
        return real_open(file, mode, *args, **kwargs)

    def no_temp(*a, **k):
        raise AssertionError("temporary file created")

    colour_pairs()  # warm the cache before the guard
    monkeypatch.setattr(builtins, "open", guarded_open)
    monkeypatch.setattr(io, "open", guarded_open)
    for name in ("SpooledTemporaryFile", "TemporaryFile", "NamedTemporaryFile", "mkstemp"):
        monkeypatch.setattr(tempfile, name, no_temp)
    body = client.post("/api/screening/start").json()
    assert client.post("/api/screening/score", json={"seed": body["seed"], "answers": answers_for(body["seed"])}).status_code == 200


def test_tc_sc_10_dashboard_stores_only_outcome_text_profile(tmp_path):
    """TC-SC-10: a screening result can be saved with outcome, text and profile only; per-type counts,
    plate images or extra fields -> 422; the stored row contains no counts."""
    engine = create_engine(f"sqlite:///{tmp_path / 't.db'}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    S = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def override():
        db = S()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override
    try:
        with TestClient(app) as c:
            h = {"X-Session-Id": c.post("/api/session").json()["session_id"]}
            r = score(5, answers_for(5, ("deutan",)))
            ok = {"outcome": r["outcome"], "text": r["text"], "suggested_profile": r["suggested_profile"]}
            assert c.post("/api/results", json={"service": "screening", "data": ok}, headers=h).status_code == 201
            for extra in ({"correct": r["correct"]}, {"plate": "data:image/png;base64,AAAA"}):
                assert c.post("/api/results", json={"service": "screening", "data": {**ok, **extra}}, headers=h).status_code == 422
        with engine.connect() as conn:
            stored = " ".join(str(v) for row in conn.execute(text("SELECT data FROM results")) for v in row)
        assert "correct" not in stored and not re.search(r"\d/3", stored)
    finally:
        app.dependency_overrides.pop(get_db, None)
        engine.dispose()


def test_tc_sc_11_speed(client):
    """TC-SC-11: generating the 11 plates end-to-end takes under 5 s (dev laptop)."""
    start = time.perf_counter()
    r = client.post("/api/screening/start")
    elapsed = time.perf_counter() - start
    print(f"\nscreening start: {elapsed:.2f} s, response {len(r.content) / 1e6:.2f} MB")
    assert r.status_code == 200 and elapsed < 5
