"""Settings from environment variables, `.env` and `.env.azure` (written by infra/deploy.sh).

There is no mock or offline mode: the app refuses to start until Foundry, PostgreSQL and
Azure Storage are configured (see `missing()`).
"""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(ROOT / ".env.azure", ROOT / ".env.local", ROOT / ".env"), extra="ignore"
    )

    # Microsoft Foundry
    foundry_project_endpoint: str = ""
    model_deployment: str = "gpt-4.1"
    auditor_agent: str = "siteguard-auditor"
    reporter_agent: str = "siteguard-report-writer"
    rules_vector_store_id: str = ""

    # PostgreSQL (SQLAlchemy URL, e.g. postgresql+psycopg://user:pw@host:5432/siteguard?sslmode=require)
    database_url: str = ""

    # Azure Storage (Entra ID via account URLs, or a connection string)
    storage_blob_url: str = ""
    storage_queue_url: str = ""
    storage_connection_string: str = ""
    photo_queue: str = "photo-jobs"
    # "azure" = Blob + Queue Storage; "local" = files on this machine + a PostgreSQL job queue
    # (used when the Azure environment only allows Foundry, e.g. LabOnDemand labs)
    storage_backend: str = "azure"
    data_dir: Path = ROOT / "data" / "files"

    # Web
    jwt_secret: str = ""
    session_hours: int = 12
    cookie_secure: bool = True
    public_url: str = "http://localhost:8000"  # used in invite / reset links

    # Plan limits (free plan)
    monthly_photo_quota: int = 500
    max_upload_mb: int = 15
    max_photos_per_audit: int = 50

    applicationinsights_connection_string: str = ""
    tracing: bool = True
    max_agent_turns: int = 12

    def missing(self) -> list[str]:
        out = []
        if not self.foundry_project_endpoint:
            out.append("FOUNDRY_PROJECT_ENDPOINT")
        if not self.database_url:
            out.append("DATABASE_URL")
        if self.storage_backend == "local":
            pass
        elif not (self.storage_connection_string or (self.storage_blob_url and self.storage_queue_url)):
            out.append("STORAGE_BLOB_URL + STORAGE_QUEUE_URL (or STORAGE_CONNECTION_STRING)")
        if len(self.jwt_secret) < 32:
            out.append("JWT_SECRET (at least 32 characters)")
        return out


@lru_cache
def get_settings() -> Settings:
    return Settings()


def require_configured() -> Settings:
    s = get_settings()
    missing = s.missing()
    if missing:
        raise RuntimeError(
            "SiteGuard is not configured. Missing: " + ", ".join(missing)
            + ". Run ./infra/deploy.sh (see docs/foundry_guide.md)."
        )
    return s
