"""Colour identification routes.

POST /api/color-id/analyze  body = the image file itself (Content-Type image/jpeg|png|webp)
POST /api/color-id/name     body = {"r": 0-255, "g": 0-255, "b": 0-255}  (click-on-image picking)
"""

import time

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from app.services.color_id.dominant import extract_dominant_colours
from app.services.color_id.naming import describe_rgb
from app.services.image_io import decode_image, read_body_limited

router = APIRouter(prefix="/color-id")


@router.post("/analyze")
async def analyze(request: Request, response: Response) -> dict:
    t0 = time.perf_counter()
    data = await read_body_limited(request)
    t1 = time.perf_counter()
    # Decoding and clustering are CPU-heavy; a worker thread keeps the server responsive.
    image = await run_in_threadpool(decode_image, data)
    del data  # the raw bytes are no longer needed
    t2 = time.perf_counter()
    result = await run_in_threadpool(extract_dominant_colours, image)
    t3 = time.perf_counter()

    timing = {"read": t1 - t0, "decode": t2 - t1, "extract": t3 - t2, "total": t3 - t0}
    # Server-Timing shows the stages in the browser's DevTools (Network tab -> Timing).
    response.headers["Server-Timing"] = ", ".join(f"{k};dur={v * 1000:.0f}" for k, v in timing.items())
    return {
        **result,
        "image": {"width": int(image.shape[1]), "height": int(image.shape[0])},
        "timing_ms": {k: round(v * 1000) for k, v in timing.items()},
    }


class RGB(BaseModel):
    r: int = Field(ge=0, le=255)
    g: int = Field(ge=0, le=255)
    b: int = Field(ge=0, le=255)


@router.post("/name")
def name(colour: RGB) -> dict:
    return describe_rgb([colour.r, colour.g, colour.b])
