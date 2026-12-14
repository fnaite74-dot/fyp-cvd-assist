"""Screening routes (non-diagnostic). Nothing is stored.

POST /api/screening/start  -> {"seed", "plates": [{"index", "image"}], "disclaimer", "limits"}
                              plates are generated in memory; the digits are NOT sent
POST /api/screening/score  body {"seed", "answers": [2-9 or null, x11]} -> outcome, text, profile, ...
"""

import secrets
from typing import Annotated

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool

from app.services.screening.plates import PLATE_TYPES, plate_png_data_url, plate_specs
from app.services.screening.scoring import DISCLAIMER, LIMITS, score

router = APIRouter(prefix="/screening")


def _start(seed: int) -> list[dict]:
    return [{"index": i, "image": plate_png_data_url(s)} for i, s in enumerate(plate_specs(seed))]


@router.post("/start")
async def start() -> dict:
    seed = secrets.randbelow(2**31)
    plates = await run_in_threadpool(_start, seed)
    return {"seed": seed, "plates": plates, "disclaimer": DISCLAIMER, "limits": LIMITS}


class Answers(BaseModel):
    model_config = ConfigDict(extra="forbid")
    seed: Annotated[int, Field(ge=0, lt=2**31)]
    # One answer per plate: a digit 2-9, or null for "I can't see a number".
    answers: Annotated[list[Annotated[int, Field(ge=2, le=9)] | None],
                       Field(min_length=len(PLATE_TYPES), max_length=len(PLATE_TYPES))]


@router.post("/score")
def score_answers(body: Answers) -> dict:
    try:
        return score(body.seed, body.answers)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
