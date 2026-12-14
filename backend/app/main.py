"""FastAPI application entry point.

Run from the backend/ folder:  .venv\\Scripts\\python -m uvicorn app.main:app --reload
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import charts, clothing, color_id, health, results, screening
from app.config import APP_NAME, APP_VERSION, CORS_ORIGINS
from app.db.session import init_db


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Runs once at startup: make sure the database tables exist.
    init_db()
    yield


app = FastAPI(title=APP_NAME, version=APP_VERSION, lifespan=lifespan)

# The browser blocks calls from localhost:3000 to localhost:8000 unless the
# API explicitly allows that origin (CORS).
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)

# All routes live under /api so the frontend can tell them apart from pages.
app.include_router(health.router, prefix="/api", tags=["system"])
app.include_router(color_id.router, prefix="/api", tags=["colour identification"])
app.include_router(clothing.router, prefix="/api", tags=["clothing matching"])
app.include_router(charts.router, prefix="/api", tags=["map and chart check"])
app.include_router(results.router, prefix="/api", tags=["results dashboard"])
app.include_router(screening.router, prefix="/api", tags=["screening (non-diagnostic)"])
