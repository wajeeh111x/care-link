"""Validated configuration loaded from the repository .env and process environment."""

from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[4]


class Settings(BaseSettings):
    indexing_worker_enabled: bool = True
    indexing_worker_interval: float = Field(default=5.0, ge=1.0, le=300.0)
    model_config = SettingsConfigDict(
        env_file=ROOT_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )

    # PostgreSQL configuration
    database_url: SecretStr = SecretStr("")
    test_database_url: SecretStr = SecretStr("")

    jwt_secret_key: SecretStr = SecretStr("")
    jwt_issuer: str = Field(default="carelink-api", min_length=1)
    jwt_audience: str = Field(default="carelink-web", min_length=1)

    @field_validator("jwt_secret_key")
    @classmethod
    def validate_jwt_key(cls, value: SecretStr) -> SecretStr:
        key = value.get_secret_value()
        if key and (len(key.encode("utf-8")) < 32 or key != key.strip()):
            raise ValueError(
                "JWT key must contain at least 32 bytes without surrounding whitespace"
            )
        return value

    # Qdrant Cloud configuration
    qdrant_url: str = ""
    qdrant_api_key: SecretStr = SecretStr("")
    qdrant_collection: str = "patient_records"
    qdrant_timeout: int = Field(default=15, ge=1, le=60)

    groq_api_key: SecretStr = SecretStr("")
    vision_free_plan_confirmed: bool = False
    roboflow_api_key: SecretStr = SecretStr("")
    roboflow_free_plan_confirmed: bool = False
    roboflow_retina_enabled: bool = False
    roboflow_brain_enabled: bool = False
    roboflow_chest_enabled: bool = False
    roboflow_skin_enabled: bool = False
    specialist_free_space: str = ""
    specialist_secret: SecretStr = SecretStr("")
    fracture_revision: str = ""
    lesion_revision: str = ""
    llm_provider: Literal["groq"] = "groq"
    llm_base_url: str = "https://api.groq.com/openai/v1"
    llm_model: str = "llama-3.1-8b-instant"
    groq_timeout: int = Field(default=30, ge=5, le=120)

    # Application configuration
    app_env: Literal["development", "test", "production"] = "development"
    data_mode: Literal["synthetic"] = "synthetic"

    # Private local storage for development demos; never mount this directory as static.
    private_storage_path: Path = ROOT_DIR / "storage" / "private"
    storage_backend: Literal["local", "supabase"] = "local"
    supabase_url: str = ""
    supabase_service_key: SecretStr = SecretStr("")
    supabase_storage_bucket: str = "carelink-private"
    max_upload_size_bytes: int = Field(default=10_485_760, ge=1_048_576, le=50_000_000)

    @field_validator("private_storage_path")
    @classmethod
    def resolve_private_storage_path(cls, path: Path) -> Path:
        return path if path.is_absolute() else ROOT_DIR / path

    cors_origins: list[str] = [
        "http://localhost:4321",
        "http://127.0.0.1:4321",
    ]

    # Qdrant URL validation
    @field_validator("qdrant_url")
    @classmethod
    def validate_qdrant_url(cls, url: str) -> str:
        if not url:
            return url

        parsed = urlsplit(url)

        if (
            parsed.scheme != "https"
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
            or parsed.query
            or parsed.fragment
            or parsed.path not in ("", "/")
        ):
            raise ValueError("Qdrant requires a valid HTTPS cluster URL")

        _ = parsed.port
        return url.rstrip("/")

    # CORS validation
    @field_validator("cors_origins")
    @classmethod
    def validate_origins(cls, origins: list[str]) -> list[str]:
        for origin in origins:
            parsed = urlsplit(origin)

            if (
                parsed.scheme not in {"http", "https"}
                or not parsed.hostname
                or "*" in origin
                or parsed.username is not None
                or parsed.password is not None
                or parsed.path
                or parsed.query
                or parsed.fragment
            ):
                raise ValueError("CORS origins must be explicit HTTP(S) origins without paths")

            _ = parsed.port

        return origins
