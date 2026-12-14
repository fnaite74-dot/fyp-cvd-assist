"""Clothing endpoint tests (Phase 2, Step 4). Same safety rules as the colour-id endpoint."""

import base64
import builtins
import io
import sys
import tempfile
import time
from pathlib import Path

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.config import MAX_UPLOAD_BYTES
from app.main import app
from app.services.color_id.ciede2000 import ciede2000
from app.services.color_id.color_space import srgb8_to_lab
from app.services.color_id.naming import describe_rgb

sys.path.insert(0, str(Path(__file__).parent))
from synthetic_garments import make  # noqa: E402

URL = "/api/clothing/analyze"


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def jpeg(arr: np.ndarray, quality=92) -> bytes:
    buf = io.BytesIO()
    Image.fromarray(arr).save(buf, "JPEG", quality=quality)
    return buf.getvalue()


def post(client, data: bytes, **params):
    return client.post(URL, params=params, content=data, headers={"Content-Type": "image/jpeg"})


def test_tc_cm_16_valid_photo(client):
    """TC-CM-16: synthetic garment photo (one-colour background) -> 200, garment colour within dE00 3,
    5 suggestions, mask PNG at the analysis size, Server-Timing header."""
    s = make(2, one_colour_background=True)
    r = post(client, jpeg(s["image"]), profile="deutan")
    assert r.status_code == 200
    body = r.json()
    assert body["segmentation"] == "grabcut" and body["profile"] == "deutan"
    assert float(ciede2000(srgb8_to_lab(body["garment_colour"]["rgb"]), srgb8_to_lab(s["garment"]))) < 3
    assert len(body["suggestions"]) == 5
    mask = Image.open(io.BytesIO(base64.b64decode(body["mask_png"].split(",", 1)[1])))
    assert mask.size == (320, 240)
    assert "total;dur=" in r.headers["server-timing"]


def test_tc_cm_17_invalid_profile_rejected(client):
    """TC-CM-17: profile=achromat -> 422 (only none, protan, deutan, tritan are allowed)."""
    assert post(client, jpeg(make(0)["image"]), profile="achromat").status_code == 422


def test_tc_cm_18_upload_validation_reused(client):
    """TC-CM-18: fake image -> 415, empty -> 400, damaged -> 400, over 10 MB -> 413 (shared image_io)."""
    assert post(client, b"plain text, not a photo").status_code == 415
    assert post(client, b"").status_code == 400
    data = jpeg(make(0)["image"])
    assert post(client, data[: len(data) // 2]).status_code == 400
    assert post(client, b"\0" * (MAX_UPLOAD_BYTES + 1)).status_code == 413


def test_tc_cm_19_whole_image_option(client):
    """TC-CM-19: use_whole_image=true -> segmentation 'whole_image', the background colour wins."""
    s = make(2, one_colour_background=True)
    body = post(client, jpeg(s["image"]), use_whole_image="true").json()
    assert body["segmentation"] == "whole_image"
    assert float(ciede2000(srgb8_to_lab(body["garment_colour"]["rgb"]), srgb8_to_lab(s["wall"]))) < 5


def test_tc_cm_20_profile_controls_warnings(client):
    """TC-CM-20: same photo with profile none -> no warnings; result fields are the same otherwise."""
    data = jpeg(make(4)["image"])
    none = post(client, data, profile="none").json()
    assert all(x["warning"] is None for x in none["suggestions"])
    deut = post(client, data, profile="deutan").json()
    assert [x["hex"] for x in none["suggestions"]] == [x["hex"] for x in deut["suggestions"]]


def test_tc_cm_21_nothing_written_to_disk(client, monkeypatch):
    """TC-CM-21: analysing a photo (incl. building the mask PNG) opens no file for writing, no temp files."""
    describe_rgb([0, 0, 0])  # load colors.json before the guard
    data = jpeg(make(1)["image"])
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
    assert post(client, data, profile="protan").status_code == 200


def test_tc_cm_22_end_to_end_12mp(client):
    """TC-CM-22: a 12 MP (4000x3000) synthetic garment JPEG is analysed end-to-end in under 5 s (dev laptop)."""
    big = cv2.resize(make(5, one_colour_background=True)["image"], (4000, 3000), interpolation=cv2.INTER_LINEAR)
    big = np.clip(big + np.random.default_rng(7).normal(0, 4, big.shape), 0, 255).astype(np.uint8)
    data = jpeg(big, quality=90)
    start = time.perf_counter()
    r = post(client, data, profile="deutan")
    elapsed = time.perf_counter() - start
    print(f"\n12 MP garment JPEG ({len(data) / 1e6:.1f} MB): end-to-end {elapsed:.2f} s, "
          f"server stages {r.json()['timing_ms']}, segmentation {r.json()['segmentation']}")
    assert r.status_code == 200
    assert elapsed < 5
