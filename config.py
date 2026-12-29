"""Configuration for FindIt – Smart Lost & Found Management System."""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


class Config:
    """Base application configuration loaded from environment variables."""

    SECRET_KEY = os.environ.get("FINDIT_SECRET_KEY") or os.urandom(32).hex()
    DATABASE_PATH = os.environ.get(
        "FINDIT_DATABASE_PATH", str(BASE_DIR / "database" / "findit.db")
    )
    UPLOAD_FOLDER = os.environ.get(
        "FINDIT_UPLOAD_FOLDER", str(BASE_DIR / "static" / "uploads")
    )
    MAX_CONTENT_LENGTH = int(
        os.environ.get("FINDIT_MAX_UPLOAD_BYTES", str(5 * 1024 * 1024))  # 5 MB
    )
    ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}
    ALLOWED_MIME_TYPES = {"image/png", "image/jpeg", "image/webp"}
    HASH_TABLE_INITIAL_SIZE = int(os.environ.get("FINDIT_HASH_TABLE_SIZE", "17"))
    HASH_TABLE_LOAD_FACTOR_THRESHOLD = 0.70
    ITEMS_PER_PAGE = 9
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("FINDIT_COOKIE_SECURE", "0") == "1"
    ADMIN_EMAIL = os.environ.get("FINDIT_ADMIN_EMAIL", "admin@findit.edu")
    ADMIN_PASSWORD = os.environ.get("FINDIT_ADMIN_PASSWORD", "Admin@12345")
    SEED_SAMPLE_DATA = os.environ.get("FINDIT_SEED_SAMPLE_DATA", "1") == "1"


class TestingConfig(Config):
    """Testing configuration using isolated temporary resources."""

    TESTING = True
    SECRET_KEY = "test-secret-key-not-for-production"
    SEED_SAMPLE_DATA = False
    HASH_TABLE_INITIAL_SIZE = 11
