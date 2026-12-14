"""Results dashboard backend tests (sessions, saved results, privacy). DB = dashboard.

A temporary SQLite database replaces the app database for these tests only.
"""

import io
import re
import uuid

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import LargeBinary, create_engine, text
from sqlalchemy.orm import sessionmaker

from app.api.results import MAX_RESULTS_PER_SESSION
from app.db.models import Base
from app.db.session import get_db
from app.main import app


@pytest.fixture()
def env(tmp_path):
    """TestClient with a fresh temporary database; yields (client, engine)."""
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    TestSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def override():
        db = TestSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override
    with TestClient(app) as c:
        yield c, engine
    app.dependency_overrides.pop(get_db, None)
    engine.dispose()


def new_session(client) -> dict:
    sid = client.post("/api/session").json()["session_id"]
    return {"X-Session-Id": sid}


def png(arr) -> bytes:
    buf = io.BytesIO()
    Image.fromarray(arr).save(buf, "PNG")
    return buf.getvalue()


def two_colour_image() -> np.ndarray:
    img = np.full((300, 400, 3), 255, np.uint8)
    img[50:250, 40:180] = (200, 60, 50)
    img[50:250, 220:360] = (90, 140, 40)
    return img


def named(c):  # the allow-listed fields of a colour, as the frontend will send them
    return {k: c[k] for k in ("name", "family", "hex", "rgb")}


def payloads_from_real_results(client) -> dict:
    """Run the three real analysis endpoints and build save payloads from their responses."""
    body = png(two_colour_image())
    h = {"Content-Type": "image/png"}
    ci = client.post("/api/color-id/analyze", content=body, headers=h).json()
    cl = client.post("/api/clothing/analyze", params={"profile": "deutan"}, content=body, headers=h).json()
    ch = client.post("/api/charts/analyze", params={"profile": "deutan"}, content=body, headers=h).json()
    return {
        "color_id": ({"service": "color_id", "data": {
            "colours": [{**named(c), "percentage": c["percentage"]} for c in ci["colours"]],
            "other_percentage": ci["other_percentage"]}}, ci),
        "clothing": ({"service": "clothing", "data": {
            "profile": cl["profile"], "segmentation": cl["segmentation"],
            "garment_colour": named(cl["garment_colour"]) if cl["garment_colour"] else None,
            "suggestions": [{**named(s), "rule": s["rule"], "warning": s["warning"]} for s in cl["suggestions"]]}}, cl),
        "chart_check": ({"service": "chart_check", "data": {
            "palette_method": ch["palette_method"],
            "colours": [{**named(c), "percentage": c["percentage"]} for c in ch["colours"]],
            "pairs": [{"a": p["a"], "b": p["b"], "original_de00": p["original_de00"],
                       "simulated_de00": p["simulated_de00"], "flagged_for": p["flagged_for"]} for p in ch["pairs"]]}}, ch),
    }


def test_tc_db_01_session_is_anonymous_uuid(env):
    """TC-DB-01: POST /api/session -> a random UUID4 and nothing else (no account, name or email)."""
    client, _ = env
    body = client.post("/api/session").json()
    assert set(body) == {"session_id"}
    assert uuid.UUID(body["session_id"]).version == 4


def test_tc_db_02_save_list_and_delete_each_service(env):
    """TC-DB-02: save one real result per service -> listed newest first; delete one -> 2 left; delete all -> 0."""
    client, _ = env
    h = new_session(client)
    for service, (payload, _) in payloads_from_real_results(client).items():
        r = client.post("/api/results", json=payload, headers=h)
        assert r.status_code == 201, (service, r.json())
    listed = client.get("/api/results", headers=h).json()
    assert [x["service"] for x in listed] == ["chart_check", "clothing", "color_id"]
    assert client.delete(f"/api/results/{listed[0]['id']}", headers=h).status_code == 204
    assert len(client.get("/api/results", headers=h).json()) == 2
    assert client.delete("/api/results", headers=h).json() == {"deleted": 2}
    assert client.get("/api/results", headers=h).json() == []


def test_tc_db_03_other_session_cannot_read_or_delete(env):
    """TC-DB-03: session B cannot list or delete session A's results (404, same as a missing result)."""
    client, _ = env
    a, b = new_session(client), new_session(client)
    payload = payloads_from_real_results(client)["color_id"][0]
    rid = client.post("/api/results", json=payload, headers=a).json()["id"]
    assert client.get("/api/results", headers=b).json() == []
    assert client.delete(f"/api/results/{rid}", headers=b).status_code == 404
    assert client.delete("/api/results", headers=b).json() == {"deleted": 0}
    assert len(client.get("/api/results", headers=a).json()) == 1


def test_tc_db_04_unknown_or_missing_session(env):
    """TC-DB-04: missing header -> 422; unknown or malformed session ID -> 404."""
    client, _ = env
    assert client.get("/api/results").status_code == 422
    assert client.get("/api/results", headers={"X-Session-Id": str(uuid.uuid4())}).status_code == 404
    assert client.get("/api/results", headers={"X-Session-Id": "not-a-uuid"}).status_code == 404


def test_tc_db_05_invalid_data_rejected(env):
    """TC-DB-05: unknown service, extra field, bad HEX or RGB out of range -> 422; nothing stored."""
    client, _ = env
    h = new_session(client)
    good = payloads_from_real_results(client)["color_id"][0]
    bad = [
        {"service": "screening", "data": good["data"]},
        {"service": "color_id", "data": {**good["data"], "file_name": "holiday.jpg"}},
        {"service": "color_id", "data": {**good["data"], "colours": [{**good["data"]["colours"][0], "hex": "red"}]}},
        {"service": "color_id", "data": {**good["data"], "colours": [{**good["data"]["colours"][0], "rgb": [300, 0, 0]}]}},
    ]
    for p in bad:
        assert client.post("/api/results", json=p, headers=h).status_code == 422, p
    assert client.get("/api/results", headers=h).json() == []


def test_tc_db_06_images_rejected(env):
    """TC-DB-06: the full clothing/chart responses (with mask_png / simulated_png), a data URL in a name,
    or a long base64 run in a warning -> rejected; nothing stored."""
    client, _ = env
    h = new_session(client)
    pays = payloads_from_real_results(client)
    full_clothing, full_chart = pays["clothing"][1], pays["chart_check"][1]
    assert full_clothing["mask_png"].startswith("data:image/png") and full_chart["simulated_png"].startswith("data:image/png")
    attempts = [
        {"service": "clothing", "data": full_clothing},
        {"service": "chart_check", "data": full_chart},
        {"service": "color_id", "data": {**pays["color_id"][0]["data"], "colours": [
            {**pays["color_id"][0]["data"]["colours"][0], "name": "data:image/png;base64,iVBORw0KGgo"}]}},
    ]
    sug = dict(pays["clothing"][0]["data"]["suggestions"][0], warning="A" * 250)
    attempts.append({"service": "clothing", "data": {**pays["clothing"][0]["data"], "suggestions": [sug]}})
    for p in attempts:
        assert client.post("/api/results", json=p, headers=h).status_code in (413, 422)
    assert client.get("/api/results", headers=h).json() == []


def test_tc_db_07_size_and_count_limits(env):
    """TC-DB-07: a body over 20 KB -> 413; the 201st result in one session -> 409 with a clear message."""
    client, engine = env
    h = new_session(client)
    big = b'{"service": "color_id", "data": {"colours": [], "other_percentage": 0}, "x": "' + b" " * 21000 + b'"}'
    r = client.post("/api/results", content=big, headers={**h, "Content-Type": "application/json"})
    assert r.status_code == 413
    payload = payloads_from_real_results(client)["color_id"][0]
    with engine.begin() as conn:  # fill up to the limit directly (fast)
        sid = h["X-Session-Id"]
        for _ in range(MAX_RESULTS_PER_SESSION):
            conn.execute(text("INSERT INTO results (session_id, service, created_at, data) "
                              "VALUES (:s, 'color_id', CURRENT_TIMESTAMP, '{}')"), {"s": sid})
    r = client.post("/api/results", json=payload, headers=h)
    assert r.status_code == 409 and "limit of 200" in r.json()["detail"]


def test_tc_db_08_no_images_in_the_database(env):
    """TC-DB-08 (privacy, like TC-CI-41): no binary column exists; after saving a real result for every
    service, no stored value contains a data URL, PNG/JPEG signature or a long base64 run."""
    client, engine = env
    for table in Base.metadata.tables.values():
        for col in table.columns:
            assert not isinstance(col.type, LargeBinary), f"binary column {table.name}.{col.name}"
    h = new_session(client)
    for payload, _ in payloads_from_real_results(client).values():
        assert client.post("/api/results", json=payload, headers=h).status_code == 201
    with engine.connect() as conn:
        rows = conn.execute(text("SELECT * FROM results")).fetchall() + conn.execute(text("SELECT * FROM user_sessions")).fetchall()
    dump = " ".join(str(v) for row in rows for v in row)
    assert len(rows) == 3 + 1
    assert "data:image" not in dump and "base64" not in dump.lower()
    assert "\x89PNG" not in dump and "\xff\xd8\xff" not in dump
    assert not re.search(r"[A-Za-z0-9+/=]{200,}", dump)


def test_tc_db_09_cors_allows_header_and_delete():
    """TC-DB-09: a browser preflight from the frontend (port 3000) for DELETE with X-Session-Id is allowed."""
    with TestClient(app) as client:
        r = client.options("/api/results/1", headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "DELETE",
            "Access-Control-Request-Headers": "x-session-id",
        })
    assert r.status_code == 200
    assert r.headers["access-control-allow-origin"] == "http://localhost:3000"
    assert "DELETE" in r.headers["access-control-allow-methods"]
    assert "x-session-id" in r.headers["access-control-allow-headers"].lower()
