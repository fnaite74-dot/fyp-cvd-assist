"""Anonymous sessions and saved results (results dashboard, opt-in saving).

POST   /api/session          -> {"session_id": "<uuid4>"}  (no account, name or email)
POST   /api/results          save one result      header X-Session-Id
GET    /api/results          list results          header X-Session-Id
DELETE /api/results/{id}     delete one result     header X-Session-Id
DELETE /api/results          delete all results    header X-Session-Id

Privacy (images are never stored; the database holds result data only; top survey concern): the
server does NOT store what the browser sends as-is.
Each service has an allow-list schema (unknown fields -> 422), strings are short and patterned, and
the raw body is rejected if it is over 20 KB or contains anything image-like. Only the validated
fields are stored. Images, masks, simulated views and file names are never stored.
"""

import re
import uuid
from datetime import datetime, timezone
from typing import Annotated, Literal, Union

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.db.models import Result, UserSession
from app.db.session import get_db

router = APIRouter()

MAX_RESULT_BYTES = 20 * 1024  # approved safety limit
MAX_RESULTS_PER_SESSION = 200  # approved safety limit
LIMIT_MESSAGE = (f"You have reached the limit of {MAX_RESULTS_PER_SESSION} saved results. "
                 "Delete some results on your dashboard to save new ones.")
# Image-like content: data URLs, or long base64-looking runs (an encoded image is thousands of chars).
_IMAGE_LIKE = re.compile(r"data:|base64|[A-Za-z0-9+/=]{200,}", re.IGNORECASE)

# ---------- Allow-list schemas (unknown fields are rejected) ----------
Hex = Annotated[str, Field(pattern=r"^#[0-9a-f]{6}$")]
Channel = Annotated[int, Field(ge=0, le=255)]
RGB = Annotated[list[Channel], Field(min_length=3, max_length=3)]
Name = Annotated[str, Field(min_length=1, max_length=60)]
Family = Literal["black", "white", "grey", "red", "orange", "yellow", "green", "blue", "purple", "pink", "brown"]
Percent = Annotated[float, Field(ge=0, le=100)]
CvdType = Literal["protan", "deutan", "tritan"]
DeltaE = Annotated[float, Field(ge=0, le=200)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class NamedColour(Strict):
    name: Name
    family: Family
    hex: Hex
    rgb: RGB


class ColourWithShare(NamedColour):
    percentage: Percent


class ColourIdData(Strict):
    colours: Annotated[list[ColourWithShare], Field(max_length=8)]
    other_percentage: Percent


class Suggestion(NamedColour):
    rule: Literal["complementary", "analogous", "triadic", "contrasting neutral", "tonal neutral"]
    warning: Annotated[str, Field(max_length=300)] | None


class ClothingData(Strict):
    profile: Literal["none", "protan", "deutan", "tritan"]
    segmentation: Literal["grabcut", "whole_image", "failed_used_whole_image"]
    garment_colour: NamedColour | None
    suggestions: Annotated[list[Suggestion], Field(max_length=5)]


class SimulatedDeltaE(Strict):
    protan: DeltaE
    deutan: DeltaE
    tritan: DeltaE


class Pair(Strict):
    a: NamedColour
    b: NamedColour
    original_de00: DeltaE
    simulated_de00: SimulatedDeltaE
    flagged_for: Annotated[list[CvdType], Field(min_length=1, max_length=3)]


class ChartData(Strict):
    palette_method: Literal["exact", "approximate_gradient"]
    colours: Annotated[list[ColourWithShare], Field(max_length=50)]
    pairs: Annotated[list[Pair], Field(max_length=100)]


class ScreeningData(Strict):
    """Only the outcome, its text and the suggested profile. Per-type counts are NOT stored
    (health-related data kept minimal, decided 2026-12-08)."""
    outcome: Literal["inconclusive", "mixed", "no_tendency", "blue_yellow", "red_green"]
    text: Annotated[str, Field(min_length=1, max_length=400)]
    suggested_profile: Literal["none", "protan", "deutan", "tritan"] | None


class SaveColourId(Strict):
    service: Literal["color_id"]
    data: ColourIdData


class SaveClothing(Strict):
    service: Literal["clothing"]
    data: ClothingData


class SaveChart(Strict):
    service: Literal["chart_check"]
    data: ChartData


class SaveScreening(Strict):
    service: Literal["screening"]
    data: ScreeningData


SaveRequest = TypeAdapter(Annotated[Union[SaveColourId, SaveClothing, SaveChart, SaveScreening],
                                    Field(discriminator="service")])


# ---------- Session handling ----------
def current_session(x_session_id: str = Header(...), db: Session = Depends(get_db)) -> UserSession:
    """The anonymous session named in the X-Session-Id header; 404 if unknown (never another user's)."""
    try:
        uuid.UUID(x_session_id, version=4)
    except ValueError:
        raise HTTPException(status_code=404, detail="Session not found.")
    s = db.get(UserSession, x_session_id)
    if s is None:
        raise HTTPException(status_code=404, detail="Session not found.")
    return s


def _out(r: Result) -> dict:
    ts = r.created_at
    # Stored in UTC; SQLite drops the time zone, so mark it again (otherwise browsers read it as local time).
    if isinstance(ts, datetime) and ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)
    created = ts.isoformat() if isinstance(ts, datetime) else str(ts)
    return {"id": r.id, "service": r.service, "created_at": created, "data": r.data}


@router.post("/session")
def create_session(db: Session = Depends(get_db)) -> dict:
    s = UserSession(id=str(uuid.uuid4()))  # random, cannot be guessed; no personal data
    db.add(s)
    db.commit()
    return {"session_id": s.id}


@router.post("/results", status_code=201)
async def save_result(request: Request, s: UserSession = Depends(current_session), db: Session = Depends(get_db)) -> dict:
    body = await request.body()
    if len(body) > MAX_RESULT_BYTES:
        raise HTTPException(status_code=413, detail="This result is too large to save (limit 20 KB).")
    if _IMAGE_LIKE.search(body.decode("utf-8", errors="replace")):
        raise HTTPException(status_code=422, detail="Images cannot be saved. Only result data (names and codes) is stored.")
    try:
        item = SaveRequest.validate_json(body)
    except ValidationError as e:
        raise HTTPException(status_code=422, detail=f"This result could not be saved: {e.error_count()} invalid field(s).")

    count = db.scalar(select(func.count()).select_from(Result).where(Result.session_id == s.id))
    if count >= MAX_RESULTS_PER_SESSION:
        raise HTTPException(status_code=409, detail=LIMIT_MESSAGE)

    # Store only the validated, allow-listed fields (rebuilt by the schema, not the raw body).
    r = Result(session_id=s.id, service=item.service, data=item.data.model_dump())
    db.add(r)
    db.commit()
    db.refresh(r)
    return _out(r)


@router.get("/results")
def list_results(s: UserSession = Depends(current_session), db: Session = Depends(get_db)) -> list[dict]:
    rows = db.scalars(select(Result).where(Result.session_id == s.id).order_by(Result.created_at.desc(), Result.id.desc()))
    return [_out(r) for r in rows]


@router.delete("/results/{result_id}", status_code=204)
def delete_result(result_id: int, s: UserSession = Depends(current_session), db: Session = Depends(get_db)) -> Response:
    r = db.get(Result, result_id)
    if r is None or r.session_id != s.id:  # another session's result looks exactly like a missing one
        raise HTTPException(status_code=404, detail="Result not found.")
    db.delete(r)
    db.commit()
    return Response(status_code=204)


@router.delete("/results")
def delete_all_results(s: UserSession = Depends(current_session), db: Session = Depends(get_db)) -> dict:
    n = db.execute(delete(Result).where(Result.session_id == s.id)).rowcount
    db.commit()
    return {"deleted": n}
