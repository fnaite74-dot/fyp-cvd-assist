"""Health check: lets the frontend (and us) confirm the backend is running."""

from fastapi import APIRouter

from app.config import APP_VERSION
from app.db.session import check_db

router = APIRouter()


@router.get("/health")
def health() -> dict:
    db_ok = check_db()
    return {
        # "degraded" means the API answers but the database does not.
        "status": "ok" if db_ok else "degraded",
        "version": APP_VERSION,
        "database": "ok" if db_ok else "unavailable",
    }
