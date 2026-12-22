"""Configuration settings for Helpdesk AI Agent using pydantic-settings."""

from __future__ import annotations

import json
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings read from environment variables or .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # LLM Settings (ONLY from environment variables)
    llm_provider: str = Field(
        default="openai",
        alias="LLM_PROVIDER",
        description="LLM provider name: openai, google_genai, groq, anthropic",
    )
    llm_model: str = Field(
        default="gpt-4o-mini",
        alias="LLM_MODEL",
        description="LLM model identifier",
    )

    # API Keys
    openai_api_key: str | None = Field(default=None, alias="OPENAI_API_KEY")
    gemini_api_key: str | None = Field(default=None, alias="GEMINI_API_KEY")
    google_api_key: str | None = Field(default=None, alias="GOOGLE_API_KEY")
    groq_api_key: str | None = Field(default=None, alias="GROQ_API_KEY")
    anthropic_api_key: str | None = Field(default=None, alias="ANTHROPIC_API_KEY")

    # Database Settings
    database_url: str = Field(
        default="postgresql://helpdesk_user:helpdesk_pass@localhost:5432/helpdesk_db",
        alias="DATABASE_URL",
        description="PostgreSQL connection URL (read-only role in production)",
    )
    delete_database_url: str | None = Field(
        default=None,
        alias="DELETE_DATABASE_URL",
        description="Optional separate PostgreSQL connection URL for DELETE operations",
    )
    test_database_url: str | None = Field(
        default=None,
        alias="TEST_DATABASE_URL",
        description="Separate PostgreSQL connection URL for integration tests",
    )
    use_sqlite_fallback: bool = Field(
        default=True,
        alias="USE_SQLITE_FALLBACK",
        description="Fallback to local SQLite if Postgres is unreachable",
    )
    sqlite_db_path: Path = Field(
        default=Path("db/helpdesk.db"),
        alias="SQLITE_DB_PATH",
        description="SQLite database path for offline / local testing",
    )

    # RAG Settings
    policies_dir: Path = Field(
        default=Path("data/policies"),
        alias="POLICIES_DIR",
        description="Directory containing Markdown policy documents",
    )
    chroma_persist_dir: Path = Field(
        default=Path("chroma_db"),
        alias="CHROMA_PERSIST_DIR",
        description="Persistence directory for Chroma vector store",
    )
    # Floor set to 0.30 based on 22-vs-20 SAMY similarity study:
    # - General knowledge queries scored 0.048-0.099 (cleanly dropped here).
    # - Valid policy queries started at 0.374, while near-miss unanswerable queries
    #   (interns, contractors, other companies) overlapped across 0.37-0.59.
    # - The strict LLM groundedness check in qa.py handles that overlap band.
    similarity_threshold: float = Field(
        default=0.30,
        alias="SIMILARITY_THRESHOLD",
        description="Minimum similarity floor before running groundedness check and answering",
    )
    retrieval_top_k: int = Field(
        default=5,
        alias="RETRIEVAL_TOP_K",
        description="Number of top policy chunks retrieved per RAG query",
    )

    # Logging
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")
    app_env: str = Field(default="development", alias="APP_ENV")
    audit_log_path: Path = Field(default=Path("logs/audit.jsonl"), alias="AUDIT_LOG_PATH")
    company_branding_file: Path | None = Field(
        default=None,
        alias="COMPANY_BRANDING_FILE",
        description="Optional path to operator-managed JSON file of per-company branding configs",
    )

    # Rate Limiting
    rate_limit_per_user: int = Field(default=30, alias="RATE_LIMIT_PER_USER")
    rate_limit_per_company: int = Field(default=200, alias="RATE_LIMIT_PER_COMPANY")
    rate_limit_window_seconds: int = Field(default=60, alias="RATE_LIMIT_WINDOW_SECONDS")

    # FastAPI JWT Authentication & Per-Company CORS
    jwt_secret: str | None = Field(default=None, alias="JWT_SECRET")
    company_jwt_secrets: str | None = Field(default=None, alias="COMPANY_JWT_SECRETS")
    company_allowed_origins: str | None = Field(default=None, alias="COMPANY_ALLOWED_ORIGINS")
    jwt_issuer: str = Field(default="helpdesk-auth", alias="JWT_ISSUER")
    jwt_audience: str = Field(default="helpdesk-api", alias="JWT_AUDIENCE")

    def get_company_jwt_secrets(self) -> dict[str, str]:
        """Parse per-company JWT signing secrets from COMPANY_JWT_SECRETS JSON."""
        if not self.company_jwt_secrets or not self.company_jwt_secrets.strip():
            return {}
        data = json.loads(self.company_jwt_secrets)
        if not isinstance(data, dict):
            raise ValueError(
                "COMPANY_JWT_SECRETS must be a JSON object mapping company_id to secret."
            )
        return {str(k).strip().lower(): str(v).strip() for k, v in data.items()}

    def get_company_allowed_origins(self) -> dict[str, list[str]]:
        """Parse per-company CORS allowed origins from COMPANY_ALLOWED_ORIGINS JSON."""
        if not self.company_allowed_origins or not self.company_allowed_origins.strip():
            return {}
        data = json.loads(self.company_allowed_origins)
        if not isinstance(data, dict):
            raise ValueError(
                "COMPANY_ALLOWED_ORIGINS must be a JSON object mapping company_id to origin list."
            )
        parsed: dict[str, list[str]] = {}
        for cid, origins in data.items():
            if not isinstance(origins, list):
                raise ValueError(f"Allowed origins for '{cid}' must be a list of origin strings.")
            parsed[str(cid).strip().lower()] = [str(o).strip().rstrip("/") for o in origins]
        return parsed

    def get_active_api_key(self) -> str | None:
        """Resolve the active API key according to the configured LLM provider."""
        provider = self.llm_provider.lower().strip()
        if provider == "openai":
            return self.openai_api_key
        if provider in ("google_genai", "gemini"):
            key = self.gemini_api_key or self.google_api_key
            if key:
                import os
                os.environ["GOOGLE_API_KEY"] = key
                os.environ["GEMINI_API_KEY"] = key
            return key
        if provider == "groq":
            return self.groq_api_key
        if provider == "anthropic":
            return self.anthropic_api_key
        return None


# Global singleton instance
settings = Settings()
