"""Colour identification endpoint tests (Phase 1, Step 4). Images are generated in the tests."""

import builtins
import io
import tempfile
import time

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageCms

from app.config import MAX_UPLOAD_BYTES
from app.main import app
from app.services.color_id.naming import describe_rgb
from app.services.image_io import decode_image

URL = "/api/color-id/analyze"
RED, BLUE = (200, 30, 40), (30, 60, 170)


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def two_colour_image(mode="RGB", size=(200, 100)) -> Image.Image:
    """Left half red, right half blue."""
    w, h = size
    arr = np.zeros((h, w, 3), dtype=np.uint8)
    arr[:, : w // 2] = RED
    arr[:, w // 2 :] = BLUE
    return Image.fromarray(arr).convert(mode)


def encode(img: Image.Image, fmt: str, **kw) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format=fmt, **kw)
    return buf.getvalue()


def post(client, data: bytes, content_type="image/jpeg"):
    return client.post(URL, content=data, headers={"Content-Type": content_type})


@pytest.mark.parametrize("fmt, kw", [("JPEG", {"quality": 95}), ("PNG", {}), ("WEBP", {"lossless": True})])
def test_tc_ci_31_valid_formats_accepted(client, fmt, kw):
    """TC-CI-31: valid JPG, PNG and WEBP return 200 with the two colours and a Server-Timing header."""
    r = post(client, encode(two_colour_image(), fmt, **kw), f"image/{fmt.lower()}")
    assert r.status_code == 200
    body = r.json()
    assert len(body["colours"]) == 2
    assert {round(c["percentage"]) for c in body["colours"]} == {50}
    assert body["image"] == {"width": 200, "height": 100}
    assert "total;dur=" in r.headers["server-timing"]


def test_tc_ci_32_fake_image_rejected(client):
    """TC-CI-32: a text file sent as image/jpeg (as if renamed to .jpg) -> 415."""
    r = post(client, b"this is not an image, just text pretending to be photo.jpg")
    assert r.status_code == 415
    assert "not a supported image" in r.json()["detail"]


def test_tc_ci_33_gif_rejected(client):
    """TC-CI-33: a real image in a format that is not allowed (GIF) -> 415."""
    assert post(client, encode(two_colour_image(), "GIF"), "image/gif").status_code == 415


def test_tc_ci_34_over_10mb_rejected(client):
    """TC-CI-34: a body of 10 MB + 1 byte -> 413, with and without a Content-Length header."""
    big = b"\0" * (MAX_UPLOAD_BYTES + 1)
    assert post(client, big).status_code == 413

    def chunks():  # streamed body: no Content-Length, so the streaming cap must catch it
        for i in range(0, len(big), 1024 * 1024):
            yield big[i : i + 1024 * 1024]

    r = client.post(URL, content=chunks(), headers={"Content-Type": "image/jpeg"})
    assert r.status_code == 413


def test_tc_ci_35_empty_body_rejected(client):
    """TC-CI-35: an empty body -> 400."""
    assert post(client, b"").status_code == 400


def test_tc_ci_36_damaged_image_rejected(client):
    """TC-CI-36: a JPEG cut in half (damaged/incomplete) -> 400."""
    data = encode(two_colour_image(size=(400, 400)), "JPEG", quality=95)
    r = post(client, data[: len(data) // 2])
    assert r.status_code == 400


def test_tc_ci_37_decompression_bomb_rejected(client):
    """TC-CI-37: a small PNG claiming 48 MP (over the 40 MP limit) -> 413."""
    data = encode(Image.new("1", (8000, 6000)), "PNG")
    assert len(data) < MAX_UPLOAD_BYTES  # the file itself is small
    assert post(client, data, "image/png").status_code == 413


def test_tc_ci_38_exif_orientation_fixed():
    """TC-CI-38: a JPEG stored sideways with EXIF orientation 6 is decoded upright."""
    img = two_colour_image(size=(200, 100))  # wide: red left, blue right
    exif = Image.Exif()
    exif[0x0112] = 6  # Orientation: rotate 90 degrees clockwise to display
    arr = decode_image(encode(img, "JPEG", quality=95, exif=exif))
    assert arr.shape[:2] == (200, 100)  # now tall
    # After a 90 degree clockwise turn, the left (red) half is on top.
    assert np.abs(arr[10, 50].astype(int) - RED).max() < 10
    assert np.abs(arr[190, 50].astype(int) - BLUE).max() < 10


def test_tc_ci_39_srgb_profile_and_bad_profile():
    """TC-CI-39: an embedded sRGB profile keeps colours (within 2/255); a broken profile is ignored."""
    img = two_colour_image()
    srgb_icc = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    arr = decode_image(encode(img, "PNG", icc_profile=srgb_icc))
    assert np.abs(arr[50, 10].astype(int) - RED).max() <= 2
    arr = decode_image(encode(img, "PNG", icc_profile=b"not a real profile"))
    assert tuple(arr[50, 10]) == RED


def test_tc_ci_40_transparency_respected(client):
    """TC-CI-40: in an RGBA PNG, the transparent half is ignored."""
    img = two_colour_image("RGBA")
    a = np.array(img)
    a[:, 100:, 3] = 0  # blue half fully transparent
    r = post(client, encode(Image.fromarray(a), "PNG"), "image/png")
    assert r.status_code == 200
    assert [c["rgb"] for c in r.json()["colours"]] == [list(RED)]


def test_tc_ci_41_nothing_written_to_disk(client, monkeypatch):
    """TC-CI-41: analysing an image opens no file for writing and creates no temp file."""
    describe_rgb([0, 0, 0])  # load colors.json first (a read, before the guard is active)
    data = encode(two_colour_image(size=(1600, 1200)), "PNG")  # > 1 MB would spool in multipart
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
    assert post(client, data, "image/png").status_code == 200


def test_tc_ci_42_name_endpoint(client):
    """TC-CI-42: /name returns the description for an RGB value and rejects values over 255."""
    r = client.post("/api/color-id/name", json={"r": 232, "g": 232, "b": 232})
    assert r.status_code == 200
    assert r.json()["name"] == "white" and r.json()["hex"] == "#e8e8e8"
    assert client.post("/api/color-id/name", json={"r": 300, "g": 0, "b": 0}).status_code == 422


def test_tc_ci_43_end_to_end_12mp(client):
    """TC-CI-43: a 12 MP (4000x3000) JPEG is analysed end-to-end in under 5 s on the dev laptop.

    The image is SYNTHETIC (smooth gradients + 4 colour regions + noise), not a real photo.
    Real photos are timed with scripts/benchmark.py.
    """
    h, w = 3000, 4000
    y, x = np.mgrid[0:h, 0:w]
    base = np.zeros((h, w, 3))
    base[: h // 2, : w // 2] = (200, 60, 50)
    base[: h // 2, w // 2 :] = (40, 90, 170)
    base[h // 2 :, : w // 2] = (230, 200, 90)
    base[h // 2 :, w // 2 :] = (60, 140, 70)
    base += (x / w * 30)[..., None] - (y / h * 30)[..., None]  # lighting-like gradient
    base += np.random.default_rng(6).normal(0, 4, base.shape)
    data = encode(Image.fromarray(np.clip(base, 0, 255).astype(np.uint8)), "JPEG", quality=90)

    start = time.perf_counter()
    r = post(client, data)
    elapsed = time.perf_counter() - start
    print(f"\n12 MP JPEG ({len(data) / 1e6:.1f} MB): end-to-end {elapsed:.2f} s, "
          f"server stages {r.json()['timing_ms']}, {len(r.json()['colours'])} colours")
    assert r.status_code == 200
    assert elapsed < 5
