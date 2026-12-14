"""Map and chart check route.

POST /api/charts/analyze?profile=protan|deutan|tritan
body = the image file itself (same handling as the other services; nothing is written to disk)
The profile only chooses which simulated image is returned; pairs are checked for all three types.
"""

import base64
import io
import time
from typing import Literal

import cv2
import numpy as np
from fastapi import APIRouter, Query, Request, Response
from PIL import Image
from starlette.concurrency import run_in_threadpool

from app.services.charts.check import check_chart
from app.services.cvd_simulation import simulate_srgb8
from app.services.image_io import decode_image, read_body_limited

router = APIRouter(prefix="/charts")
SIMULATED_MAX_SIDE = 1200  # approved plan: simulated image capped at 1200 px


def _simulated_png(image: np.ndarray, profile: str) -> str:
    """Simulated view (severity 1.0) as a PNG data URL, built in memory."""
    h, w = image.shape[:2]
    s = SIMULATED_MAX_SIDE / max(h, w)
    if s < 1:
        image = cv2.resize(image, (max(1, round(w * s)), max(1, round(h * s))), interpolation=cv2.INTER_AREA)
    out = image.copy()
    out[..., :3] = simulate_srgb8(image[..., :3], profile, 1.0)  # alpha (if any) is kept as is
    buf = io.BytesIO()
    Image.fromarray(out).save(buf, "PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def _analyse(image: np.ndarray, profile: str) -> dict:
    return {**check_chart(image), "simulated_png": _simulated_png(image, profile)}


@router.post("/analyze")
async def analyze(
    request: Request,
    response: Response,
    profile: Literal["protan", "deutan", "tritan"] = Query("deutan"),
) -> dict:
    t0 = time.perf_counter()
    data = await read_body_limited(request)
    t1 = time.perf_counter()
    image = await run_in_threadpool(decode_image, data)
    del data
    t2 = time.perf_counter()
    result = await run_in_threadpool(_analyse, image, profile)
    t3 = time.perf_counter()

    timing = {"read": t1 - t0, "decode": t2 - t1, "analyse": t3 - t2, "total": t3 - t0}
    response.headers["Server-Timing"] = ", ".join(f"{k};dur={v * 1000:.0f}" for k, v in timing.items())
    return {**result, "profile": profile,
            "image": {"width": int(image.shape[1]), "height": int(image.shape[0])},
            "timing_ms": {k: round(v * 1000) for k, v in timing.items()}}
