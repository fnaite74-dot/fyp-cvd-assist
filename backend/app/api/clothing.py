"""Clothing colour matching route.

POST /api/clothing/analyze?profile=none|protan|deutan|tritan&use_whole_image=false
body = the image file itself (same as /api/color-id/analyze; nothing is written to disk)
"""

import base64
import io
import time
from typing import Literal

import numpy as np
from fastapi import APIRouter, Query, Request, Response
from PIL import Image
from starlette.concurrency import run_in_threadpool

from app.services.clothing.garment import analyse_garment
from app.services.clothing.matching import suggest
from app.services.image_io import decode_image, read_body_limited

router = APIRouter(prefix="/clothing")


def _mask_png(mask: np.ndarray) -> str:
    """Detected garment area as a small black/white PNG data URL (built in memory)."""
    buf = io.BytesIO()
    Image.fromarray(np.where(mask, 255, 0).astype(np.uint8), "L").save(buf, "PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def _analyse(image: np.ndarray, profile: str, use_whole_image: bool) -> dict:
    g = analyse_garment(image, use_whole_image=use_whole_image)
    base = g["garment_colour"]
    return {
        "garment_colour": base,
        "garment_colours": g["garment_colours"],
        "segmentation": g["segmentation"],
        "garment_share": g["garment_share"],
        "mask_png": _mask_png(g["mask"]),
        "suggestions": suggest(base["rgb"], profile) if base else [],
    }


@router.post("/analyze")
async def analyze(
    request: Request,
    response: Response,
    profile: Literal["none", "protan", "deutan", "tritan"] = Query("none"),
    use_whole_image: bool = Query(False),
) -> dict:
    t0 = time.perf_counter()
    data = await read_body_limited(request)
    t1 = time.perf_counter()
    image = await run_in_threadpool(decode_image, data)
    del data
    t2 = time.perf_counter()
    result = await run_in_threadpool(_analyse, image, profile, use_whole_image)
    t3 = time.perf_counter()

    timing = {"read": t1 - t0, "decode": t2 - t1, "analyse": t3 - t2, "total": t3 - t0}
    response.headers["Server-Timing"] = ", ".join(f"{k};dur={v * 1000:.0f}" for k, v in timing.items())
    return {**result, "profile": profile,
            "image": {"width": int(image.shape[1]), "height": int(image.shape[0])},
            "timing_ms": {k: round(v * 1000) for k, v in timing.items()}}
