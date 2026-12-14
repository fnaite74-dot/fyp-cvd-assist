"""Map/chart check endpoint tests (Phase 3, Step 3). Same safety rules as the other endpoints.

Charts here are simple blocks built with NumPy (white background, coloured bars, black axis),
so these tests do not need matplotlib.
"""

import base64
import builtins
import io
import json
import tempfile
import time

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.config import DATA_DIR, MAX_UPLOAD_BYTES
from app.main import app
from app.services.charts.check import NO_FLAGS, SUGGESTIONS
from app.services.color_id.naming import describe_rgb

URL = "/api/charts/analyze"
RED, GREEN = (200, 60, 50), (90, 140, 40)  # flagged for deutan only (TC-CH-09)


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def block_chart(colours, size=(600, 800)) -> np.ndarray:
    h, w = size
    img = np.full((h, w, 3), 255, np.uint8)
    img[h - 40 : h - 36, 40 : w - 20] = 0  # black x axis
    bw = (w - 80) // len(colours)
    for i, c in enumerate(colours):
        img[100 + 30 * i : h - 40, 60 + i * bw : 60 + i * bw + bw - 20] = c
    return img


def png(arr) -> bytes:
    buf = io.BytesIO()
    Image.fromarray(arr).save(buf, "PNG")
    return buf.getvalue()


def post(client, data: bytes, ctype="image/png", **params):
    return client.post(URL, params=params, content=data, headers={"Content-Type": ctype})


def test_tc_ch_11_red_green_chart_flagged(client):
    """TC-CH-11: red/green bar chart, profile deutan -> 200, 2 colours, one pair flagged for deutan,
    fixed suggestions, simulated PNG of the image size, Server-Timing header."""
    r = post(client, png(block_chart([RED, GREEN])), profile="deutan")
    assert r.status_code == 200
    body = r.json()
    assert sorted(c["rgb"] for c in body["colours"]) == sorted([list(RED), list(GREEN)])
    assert len(body["pairs"]) == 1 and body["pairs"][0]["flagged_for"] == ["deutan"]
    assert body["suggestions"] == SUGGESTIONS and body["message"] is None
    sim = Image.open(io.BytesIO(base64.b64decode(body["simulated_png"].split(",", 1)[1])))
    assert sim.size == (800, 600)
    assert "total;dur=" in r.headers["server-timing"]


def test_tc_ch_12_okabe_ito_chart_not_flagged(client):
    """TC-CH-12: bar chart in the 7 chromatic Okabe-Ito colours -> no pairs flagged, the 'no flags' message."""
    pal = [tuple(p["rgb"]) for p in json.loads((DATA_DIR / "okabe_ito" / "okabe_ito.json").read_text())][1:]
    body = post(client, png(block_chart(pal))).json()
    assert len(body["colours"]) == 7
    assert body["pairs"] == [] and body["suggestions"] == [] and body["message"] == NO_FLAGS


def test_tc_ch_13_profile_validation(client):
    """TC-CH-13: profile=none or achromat -> 422; default profile is deutan."""
    data = png(block_chart([RED, GREEN]))
    assert post(client, data, profile="none").status_code == 422
    assert post(client, data, profile="achromat").status_code == 422
    assert post(client, data).json()["profile"] == "deutan"


def test_tc_ch_14_simulated_image_follows_profile(client):
    """TC-CH-14: the simulated image differs between protan and tritan; pairs are the same for both."""
    data = png(block_chart([RED, GREEN]))
    p, t = post(client, data, profile="protan").json(), post(client, data, profile="tritan").json()
    assert p["simulated_png"] != t["simulated_png"]
    assert p["pairs"] == t["pairs"]


def test_tc_ch_15_upload_validation_reused(client):
    """TC-CH-15: fake image -> 415, empty -> 400, damaged -> 400, over 10 MB -> 413 (shared image_io)."""
    assert post(client, b"not a chart, just text").status_code == 415
    assert post(client, b"").status_code == 400
    data = png(block_chart([RED, GREEN]))
    assert post(client, data[: len(data) // 2]).status_code == 400
    assert post(client, b"\0" * (MAX_UPLOAD_BYTES + 1)).status_code == 413


def test_tc_ch_16_neutral_chart(client):
    """TC-CH-16: chart drawn only in greys -> no colours, no pairs, the 'no flags' message."""
    body = post(client, png(block_chart([(60, 60, 60), (150, 150, 150)]))).json()
    assert body["colours"] == [] and body["pairs"] == [] and body["message"] == NO_FLAGS


def test_tc_ch_17_nothing_written_to_disk(client, monkeypatch):
    """TC-CH-17: analysing a chart (incl. building the simulated PNG) opens no file for writing, no temp files."""
    describe_rgb([0, 0, 0])  # load colors.json before the guard
    data = png(block_chart([RED, GREEN]))
    real_open = builtins.open

    def guarded_open(file, mode="r", *args, **kwargs):
        if any(m in mode for m in "wax+"):
            raise AssertionError(f"file opened for writing: {file}")
        return real_open(file, mode, *args, **kwargs)

    def no_temp(*a, **k):
        raise AssertionError("temporary file created")

    monkeypatch.setattr(builtins, "open", guarded_open)
    monkeypatch.setattr(io, "open", guarded_open)
    for name in ("SpooledTemporaryFile", "TemporaryFile", "NamedTemporaryFile", "mkstemp"):
        monkeypatch.setattr(tempfile, name, no_temp)
    assert post(client, data).status_code == 200


def test_tc_ch_18_end_to_end_12mp(client):
    """TC-CH-18: a 12 MP (4000x3000) chart PNG is analysed end-to-end in under 5 s (dev laptop)."""
    data = png(block_chart([RED, GREEN, (0, 114, 178), (230, 159, 0)], size=(3000, 4000)))
    start = time.perf_counter()
    r = post(client, data, profile="deutan")
    elapsed = time.perf_counter() - start
    print(f"\n12 MP chart PNG ({len(data) / 1e6:.2f} MB): end-to-end {elapsed:.2f} s, server stages {r.json()['timing_ms']}")
    assert r.status_code == 200
    assert elapsed < 5
