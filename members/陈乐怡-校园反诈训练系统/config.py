"""应用配置。"""
import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


class Config:
    """Flask 基础配置。"""

    SECRET_KEY = os.environ.get("SECRET_KEY", "campus-antifraud-dev-secret-key")
    DATABASE = os.environ.get(
        "DATABASE", os.path.join(BASE_DIR, "instance", "antifraud.sqlite3")
    )
    UPLOAD_FOLDER = os.environ.get(
        "UPLOAD_FOLDER", os.path.join(BASE_DIR, "instance", "uploads")
    )
    MAX_CONTENT_LENGTH = 10 * 1024 * 1024
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    JSON_AS_ASCII = False
