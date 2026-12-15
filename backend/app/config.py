"""Central settings for the backend.

Values can be overridden with environment variables, so the same code runs
on Windows, Linux and (later) against PostgreSQL without edits.
"""

import os
from pathlib import Path

APP_NAME = "CVD Assist API"
APP_VERSION = "0.1.0"

# backend/ folder; used to build paths that work on both Windows and Linux.
BACKEND_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BACKEND_DIR / "data"

# SQLite file for development. Swap the URL for PostgreSQL later,
# e.g. postgresql+psycopg://user:pass@host/db
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{BACKEND_DIR / 'cvd_assist.db'}")

# Frontend origins allowed to call the API (Next.js dev server by default).
CORS_ORIGINS = os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",")

# Upload rules: JPEG, PNG or WEBP only, at most 10 MB. Enforced by the backend in services/image_io.py;
# the frontend mirrors them so users get an early message.
ALLOWED_IMAGE_FORMATS = {"JPEG", "PNG", "WEBP"}  # checked on the decoded file, not the name
MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB
# Decompression-bomb guard: a tiny file can claim huge dimensions. 40 MP covers 12-36 MP
# cameras; most 48/50 MP phones save 12 MP by default.
MAX_IMAGE_PIXELS = 40_000_000
