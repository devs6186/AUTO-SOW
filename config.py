"""App configuration from environment."""
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # ── LLM (Phase-1, preserved) ───────────────────────────────────────────────
    openai_api_key: str = ""
    openai_api_base: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-4o"
    openai_api_version: str | None = None
    log_level: str = "INFO"

    # ── Database ───────────────────────────────────────────────────────────────
    database_url: str = "postgresql+asyncpg://autosow:autosow@localhost:5432/autosow"
    database_url_sync: str = "postgresql://autosow:autosow@localhost:5432/autosow"
    database_pool_size: int = 10
    database_max_overflow: int = 20

    # ── Redis / Celery ─────────────────────────────────────────────────────────
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/0"
    celery_result_backend: str = "redis://localhost:6379/0"

    # ── JWT Auth ───────────────────────────────────────────────────────────────
    secret_key: str = "change-me-in-production-use-32-plus-chars"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 60

    # ── Storage ────────────────────────────────────────────────────────────────
    storage_backend: str = "local"          # local | s3 | azure
    storage_base_path: str = "./data/storage"
    s3_bucket: str = ""
    s3_region: str = "us-east-1"
    aws_access_key_id: str = ""
    aws_secret_access_key: str = ""

    # ── Provider OAuth ─────────────────────────────────────────────────────────
    zoom_client_id: str = ""
    zoom_client_secret: str = ""
    zoom_redirect_uri: str = "http://localhost:8000/providers/zoom/callback"
    zoom_verification_token: str = ""

    teams_client_id: str = ""
    teams_client_secret: str = ""
    teams_tenant_id: str = "common"
    teams_redirect_uri: str = "http://localhost:8000/providers/teams/callback"

    google_client_id: str = ""
    google_client_secret: str = ""
    google_redirect_uri: str = "http://localhost:8000/providers/google/callback"

    # ── ASR ────────────────────────────────────────────────────────────────────
    whisper_model: str = "base"             # tiny | base | small | medium | large
    whisper_device: str = "cpu"             # cpu | cuda
    use_openai_whisper_api: bool = False    # True = OpenAI API; False = local whisper

    # ── OCR ────────────────────────────────────────────────────────────────────
    tesseract_cmd: str = "tesseract"

    # ── Pipeline ───────────────────────────────────────────────────────────────
    max_frames_per_recording: int = 50
    scene_change_threshold: float = 30.0

    # ── App ────────────────────────────────────────────────────────────────────
    app_host: str = "0.0.0.0"
    app_port: int = 8000

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()
