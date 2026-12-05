import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
INSTANCE_DIR = BASE_DIR / "instance"


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-change-me")
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL",
        "sqlite:///" + (INSTANCE_DIR / "site.db").as_posix(),
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    WTF_CSRF_ENABLED = True
    MAX_CONTENT_LENGTH = 8 * 1024 * 1024
    TEAM_NAME = os.environ.get("TEAM_NAME", "puzotryasbI")
    FASTCUP_TEAM_URL = os.environ.get(
        "FASTCUP_TEAM_URL",
        "https://cs2.fastcup.net/pokoyo228/tournaments/all",
    )
    FACEIT_TIMEOUT = 10
    FACEIT_API_KEY = os.environ.get("FACEIT_API_KEY", "")
    HOST = os.environ.get("HOST", "0.0.0.0")
    PORT = int(os.environ.get("PORT", "5000"))
    DEBUG = os.environ.get("FLASK_DEBUG", "1") == "1"
    UPLOAD_FOLDER = BASE_DIR / "app" / "static" / "maps"


class TestConfig(Config):
    TESTING = True
    WTF_CSRF_ENABLED = False
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
