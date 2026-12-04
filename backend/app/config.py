"""App settings, read from environment variables (or a .env file in development)."""
import os
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

# Load backend/.env if present (simple parser, no extra dependency)
_env_file = Path(__file__).resolve().parent.parent / ".env"
if _env_file.exists():
    for line in _env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def _bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


class Settings:
    # Security
    secret_key: str = os.getenv("AANKDO_SECRET_KEY", "dev-only-insecure-key-change-me-in-production")
    token_days: int = int(os.getenv("AANKDO_TOKEN_DAYS", "7"))

    # Storage
    data_dir: Path = Path(os.getenv("AANKDO_DATA_DIR", Path(__file__).resolve().parent.parent / "data"))
    # Database: SQLite file by default; set DATABASE_URL (e.g. Postgres on Cloud SQL) to keep data across restarts
    database_url: str = os.getenv("DATABASE_URL", "")
    # Cloud Storage bucket for uploaded files (empty = local folder)
    bucket: str = os.getenv("AANKDO_BUCKET", "")
    max_upload_mb: int = int(os.getenv("AANKDO_MAX_UPLOAD_MB", "10"))
    max_rows: int = int(os.getenv("AANKDO_MAX_ROWS", "200000"))

    # AI (Gemini). Either an AI Studio key for development, or Vertex AI on Google Cloud.
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "")
    use_vertex: bool = _bool("GOOGLE_GENAI_USE_VERTEXAI")
    gcp_project: str = os.getenv("GOOGLE_CLOUD_PROJECT", "")
    gcp_location: str = os.getenv("GOOGLE_CLOUD_LOCATION", "global")
    model: str = os.getenv("AANKDO_MODEL", "gemini-3.5-flash-lite,gemini-3.5-flash,gemini-3.6-flash")

    # Static frontend build (served by FastAPI in production)
    static_dir: Path = Path(os.getenv("AANKDO_STATIC_DIR", Path(__file__).resolve().parent.parent / "static"))

    @property
    def ai_enabled(self) -> bool:
        return bool(self.gemini_api_key) or (self.use_vertex and bool(self.gcp_project))


settings = Settings()
settings.data_dir.mkdir(parents=True, exist_ok=True)


# Aankdo's users are in India, but Cloud Run's clock is UTC. Use Indian time for "today"
# so demo data, the dashboard and saved ledger rows don't lag a day behind between
# midnight and 5:30 AM IST.
IST = timezone(timedelta(hours=5, minutes=30))


def today_ist() -> date:
    return datetime.now(IST).date()
