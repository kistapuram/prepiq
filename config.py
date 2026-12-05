"""Application configuration. Every secret comes from the environment (.env)."""
import os
import secrets
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
INSTANCE_DIR = BASE_DIR / "instance"

load_dotenv(BASE_DIR / ".env")


def _secret_key() -> str:
    """Use SECRET_KEY from the environment, else a random key persisted in instance/.

    Nothing is hard-coded: a fresh checkout generates its own key on first run.
    """
    key = os.environ.get("SECRET_KEY")
    if key:
        return key
    INSTANCE_DIR.mkdir(exist_ok=True)
    key_file = INSTANCE_DIR / "secret_key"
    if not key_file.exists():
        key_file.write_text(secrets.token_hex(32), encoding="utf-8")
    return key_file.read_text(encoding="utf-8").strip()


def _bool(name: str, default: bool) -> bool:
    return os.environ.get(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


def _database_url() -> str:
    """Hosts hand out postgres:// URLs; SQLAlchemy needs the driver named explicitly."""
    url = os.environ.get("DATABASE_URL", "").strip()
    if not url:
        INSTANCE_DIR.mkdir(exist_ok=True)
        return f"sqlite:///{(INSTANCE_DIR / 'prepiq.db').as_posix()}"
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url


class Config:
    SECRET_KEY = _secret_key()
    SQLALCHEMY_DATABASE_URI = _database_url()
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}  # serverless databases drop idle connections
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = _bool("SESSION_COOKIE_SECURE", False)
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SAMESITE = "Lax"
    WTF_CSRF_TIME_LIMIT = None

    # Uploads (resumes are stored outside the static folder, never served directly)
    UPLOAD_FOLDER = str(INSTANCE_DIR / "uploads")
    MAX_CONTENT_LENGTH = int(os.environ.get("MAX_UPLOAD_MB", 5)) * 1024 * 1024
    ALLOWED_RESUME_EXTENSIONS = {"pdf"}

    # LLM (optional). Without a key every AI feature uses the built-in analyzers.
    GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
    GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-flash-lite-latest").strip()
    LLM_TIMEOUT_SECONDS = int(os.environ.get("LLM_TIMEOUT_SECONDS", 25))

    # Code execution: "local" (sandboxed subprocess), "judge0" or "disabled"
    CODE_RUNNER = os.environ.get("CODE_RUNNER", "local").strip().lower()
    CODE_TIMEOUT_SECONDS = float(os.environ.get("CODE_TIMEOUT_SECONDS", 4))
    CODE_MAX_LENGTH = 20_000
    JUDGE0_URL = os.environ.get("JUDGE0_URL", "").strip().rstrip("/")
    JUDGE0_API_KEY = os.environ.get("JUDGE0_API_KEY", "").strip()

    # Readiness Engine weights (must sum to 100). Engineering assumption: the
    # project deck names the factors but not their weights.
    READINESS_WEIGHTS = {
        "aptitude": 20,
        "coding": 20,
        "resume": 15,
        "interview": 15,
        "job_match": 10,
        "cgpa": 10,
        "projects": 5,
        "certifications": 5,
    }

    LLM_MAX_CALLS_PER_HOUR = int(os.environ.get("LLM_MAX_CALLS_PER_HOUR", 200))  # protects the API quota

    # Public deployment
    TRUST_PROXY = _bool("TRUST_PROXY", False)  # true behind one reverse proxy (Render, Railway, ...)
    RATELIMIT_ENABLED = _bool("RATELIMIT_ENABLED", True)
    DEMO_ENABLED = _bool("DEMO_ENABLED", True)
    DEMO_MAX_ACCOUNTS = int(os.environ.get("DEMO_MAX_ACCOUNTS", 200))
    OFFICER_EMAIL = os.environ.get("OFFICER_EMAIL", "")
    OFFICER_PASSWORD = os.environ.get("OFFICER_PASSWORD", "")
    TZ_OFFSET_MINUTES = int(os.environ.get("TZ_OFFSET_MINUTES", 330))  # streak day boundaries (default IST)

    APTITUDE_SECONDS_PER_QUESTION = 60
    SEED_ON_START = True


class TestConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    WTF_CSRF_ENABLED = False
    GEMINI_API_KEY = ""
    CODE_RUNNER = "local"
    RATELIMIT_ENABLED = False
    OFFICER_EMAIL = ""
    OFFICER_PASSWORD = ""
