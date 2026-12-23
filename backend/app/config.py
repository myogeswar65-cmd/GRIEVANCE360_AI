import os
from functools import lru_cache
from dotenv import load_dotenv
from pydantic import BaseModel

load_dotenv()


class Settings(BaseModel):
    """Application settings loaded from environment variables."""

    app_name: str = os.getenv("APP_NAME", "GRIEVANCE360 AI API")
    app_version: str = os.getenv("APP_VERSION", "0.1.0")
    app_env: str = os.getenv("APP_ENV", "development")

    # PostgreSQL is the primary approved database.
    database_url: str = os.getenv(
        "DATABASE_URL",
        "postgresql+psycopg2://grievance_admin:change_me_in_env@localhost:5432/grievance360",
    )
    allowed_origins: str = os.getenv(
        "ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    )
    enable_dev_seed: bool = os.getenv("ENABLE_DEV_SEED", "true").lower() in ("1", "true", "yes")
    admin_api_token: str = os.getenv("ADMIN_API_TOKEN", "")

    # External n8n webhook integration (disabled until URL is explicitly configured)
    n8n_webhook_url: str = os.getenv("N8N_WEBHOOK_URL", "")
    n8n_webhook_secret: str = os.getenv("N8N_WEBHOOK_SECRET", "")
    n8n_webhook_timeout_seconds: float = float(os.getenv("N8N_WEBHOOK_TIMEOUT_SECONDS", "8.0"))
    public_api_base_url: str = os.getenv("PUBLIC_API_BASE_URL", "http://localhost:8000/api/v1")

    # Citizen email notification via standard SMTP (zero extra dependencies)
    email_enabled: bool = os.getenv("EMAIL_ENABLED", "false").lower() in ("1", "true", "yes")
    smtp_host: str = os.getenv("SMTP_HOST", "")
    smtp_port: int = int(os.getenv("SMTP_PORT", "587"))
    smtp_username: str = os.getenv("SMTP_USERNAME", "")
    smtp_password: str = os.getenv("SMTP_PASSWORD", "")
    smtp_from_email: str = os.getenv("SMTP_FROM_EMAIL", "noreply@grievance360.local")
    smtp_from_name: str = os.getenv("SMTP_FROM_NAME", "GRIEVANCE360 AI")
    smtp_use_tls: bool = os.getenv("SMTP_USE_TLS", "true").lower() in ("1", "true", "yes")
    smtp_timeout_seconds: float = float(os.getenv("SMTP_TIMEOUT_SECONDS", "10.0"))

    # Local multilingual speech-to-text (faster-whisper — zero paid APIs)
    whisper_model_size: str = os.getenv("WHISPER_MODEL_SIZE", "small")
    # Optional local fallback model (e.g. "medium") used ONLY when primary is uncertain.
    # Leave blank by default so no extra large model download is triggered unexpectedly.
    whisper_fallback_model_size: str = os.getenv("WHISPER_FALLBACK_MODEL_SIZE", "")
    whisper_device: str = os.getenv("WHISPER_DEVICE", "cpu")
    whisper_compute_type: str = os.getenv("WHISPER_COMPUTE_TYPE", "int8")
    whisper_min_language_prob: float = float(os.getenv("WHISPER_MIN_LANGUAGE_PROB", "0.30"))
    whisper_warn_language_prob: float = float(os.getenv("WHISPER_WARN_LANGUAGE_PROB", "0.50"))
    whisper_min_avg_logprob: float = float(os.getenv("WHISPER_MIN_AVG_LOGPROB", "-1.25"))
    whisper_max_no_speech_prob: float = float(os.getenv("WHISPER_MAX_NO_SPEECH_PROB", "0.65"))
    whisper_max_duration_seconds: float = float(os.getenv("WHISPER_MAX_DURATION_SECONDS", "300"))
    whisper_max_upload_mb: int = int(os.getenv("WHISPER_MAX_UPLOAD_MB", "25"))

    # CivicPulse clustering and SLA parameters
    cluster_radius_km: float = float(os.getenv("CLUSTER_RADIUS_KM", "1.5"))
    similarity_threshold: float = float(os.getenv("SIMILARITY_THRESHOLD", "0.24"))
    overdue_hours_critical: int = int(os.getenv("OVERDUE_HOURS_CRITICAL", "12"))
    overdue_hours_high: int = int(os.getenv("OVERDUE_HOURS_HIGH", "24"))
    overdue_hours_medium: int = int(os.getenv("OVERDUE_HOURS_MEDIUM", "72"))
    overdue_hours_low: int = int(os.getenv("OVERDUE_HOURS_LOW", "120"))

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]

    @property
    def is_postgres(self) -> bool:
        return self.database_url.startswith("postgres")

    @property
    def smtp_configured(self) -> bool:
        return bool(self.email_enabled and self.smtp_host.strip() and self.smtp_from_email.strip())


@lru_cache
def get_settings() -> Settings:
    return Settings()
