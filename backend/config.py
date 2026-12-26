import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from backend/.env if present
BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def _parse_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _parse_origins(value: str | None) -> list[str]:
    if not value:
        return ["http://localhost:5173", "http://127.0.0.1:5173"]
    return [origin.strip() for origin in value.split(",") if origin.strip()]


class Settings:
    """Central application configuration loaded from environment variables."""

    APP_NAME: str = os.getenv("APP_NAME", "Dellivery NDR Rescue")
    APP_VERSION: str = os.getenv("APP_VERSION", "1.0.0")
    APP_ENV: str = os.getenv("APP_ENV", "development")
    DEBUG: bool = _parse_bool(os.getenv("DEBUG"), default=True)
    HOST: str = os.getenv("HOST", "127.0.0.1")
    PORT: int = int(os.getenv("PORT", "8000"))

    CORS_ORIGINS: list[str] = _parse_origins(os.getenv("CORS_ORIGINS"))

    # Database configuration (Phase 4)
    DATABASE_URL: str = os.getenv("DATABASE_URL", "").strip()

    # TMS configuration (Phase 3)
    TMS_BASE_URL: str = os.getenv("TMS_BASE_URL", "https://d2fx6o52qv8n2b.cloudfront.net").rstrip("/")
    TMS_API_KEY: str = os.getenv("TMS_API_KEY", "")
    TMS_TIMEOUT: float = float(os.getenv("TMS_TIMEOUT", "20"))
    TMS_MAX_RETRIES: int = int(os.getenv("TMS_MAX_RETRIES", "3"))
    TMS_RATE_LIMIT_PER_MINUTE: int = int(os.getenv("TMS_RATE_LIMIT_PER_MINUTE", "30"))
    TMS_SAMPLE_MODE: bool = _parse_bool(os.getenv("TMS_SAMPLE_MODE"), default=False)

    # AI Provider / Gemini configuration (Phase 5)
    AI_PROVIDER: str = os.getenv("AI_PROVIDER", "gemini").strip().lower()
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "").strip()
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite"
    GEMINI_TIMEOUT: float = float(os.getenv("GEMINI_TIMEOUT", "20"))

    # Evaluation API feature flag (Phase 5/7)
    ENABLE_EVAL_ENDPOINTS: bool = _parse_bool(os.getenv("ENABLE_EVAL_ENDPOINTS"), default=False)

    @classmethod
    def is_tms_configured(cls) -> bool:
        return bool(cls.TMS_API_KEY.strip())

    @classmethod
    def is_database_configured(cls) -> bool:
        return bool(cls.DATABASE_URL.strip())

    @classmethod
    def is_gemini_configured(cls) -> bool:
        return bool(cls.GEMINI_API_KEY.strip())


settings = Settings()
