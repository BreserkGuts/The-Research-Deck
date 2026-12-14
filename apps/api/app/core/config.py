"""Application configuration and secret-safe status helpers."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Server-side application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: Literal["development", "test", "production"] = "development"
    app_name: str = "The Research Desk"
    web_origin: str = "http://localhost:3000"
    api_base_url: str = "http://localhost:8000"
    database_url: str = "sqlite+pysqlite:///./research_desk.db"
    research_provider_mode: Literal["mock", "live"] = "mock"
    llm_provider: Literal["gemini"] = "gemini"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    market_data_api_key: str = ""
    news_api_key: str = ""
    macro_data_api_key: str = ""
    log_level: str = "INFO"
    cors_origins: str = "http://localhost:3000"
    run_timeout_seconds: int = Field(default=240, ge=10, le=900)
    agent_max_retries: int = Field(default=1, ge=0, le=5)
    macro_prompt_version: str = "2.0"
    macro_regime_inference_enabled: bool = True
    macro_min_indicators_for_regime: int = Field(default=2, ge=1, le=5)
    macro_stale_days_threshold: int = Field(default=45, ge=7, le=365)

    @field_validator("research_provider_mode", mode="before")
    @classmethod
    def _normalize_mode(cls, value: str) -> str:
        return str(value).strip().lower()

    @field_validator("database_url", mode="before")
    @classmethod
    def _normalize_database_url(cls, value: str) -> str:
        url = str(value).strip()
        if url.startswith("postgres://"):
            return "postgresql+psycopg://" + url[len("postgres://") :]
        if url.startswith("postgresql://"):
            return "postgresql+psycopg://" + url[len("postgresql://") :]
        return url

    @field_validator("gemini_model", mode="before")
    @classmethod
    def _normalize_gemini_model(cls, value: str) -> str:
        cleaned = str(value or "").strip()
        return cleaned or "gemini-2.5-flash"

    @property
    def cors_origin_list(self) -> list[str]:
        origins = [
            item.strip().rstrip("/")
            for item in self.cors_origins.split(",")
            if item.strip()
        ]
        web_origin = self.web_origin.strip().rstrip("/")
        if web_origin and web_origin not in origins:
            origins.append(web_origin)
        if self.app_env in {"development", "test"}:
            for local_origin in ("http://localhost:3000", "http://127.0.0.1:3000"):
                if local_origin not in origins:
                    origins.append(local_origin)
        return origins

    def secret_values(self) -> list[str]:
        """Return configured secret strings for log redaction."""
        candidates = [
            self.gemini_api_key,
            self.market_data_api_key,
            self.news_api_key,
            self.macro_data_api_key,
        ]
        return [val for val in candidates if val and len(val.strip()) >= 4]

    def missing_live_keys(self) -> list[str]:
        """Return list of env var names missing when live mode is enabled."""
        missing: list[str] = []
        if not self.gemini_api_key.strip():
            missing.append("GEMINI_API_KEY")
        if not self.market_data_api_key.strip():
            missing.append("MARKET_DATA_API_KEY")
        if not self.news_api_key.strip():
            missing.append("NEWS_API_KEY")
        if not self.macro_data_api_key.strip():
            missing.append("MACRO_DATA_API_KEY")
        return missing

    def config_status_payload(self) -> dict[str, object]:
        """Return non-secret configuration flags for the UI and health checks."""
        return {
            "app_name": self.app_name,
            "environment": self.app_env,
            "provider_mode": self.research_provider_mode,
            "is_demo_mode": self.research_provider_mode == "mock",
            "llm_provider": self.llm_provider,
            "llm_configured": bool(self.gemini_api_key.strip()),
            "providers": {
                "market": {
                    "configured": self.research_provider_mode == "mock"
                    or bool(self.market_data_api_key.strip()),
                    "mode": self.research_provider_mode,
                },
                "news": {
                    "configured": self.research_provider_mode == "mock"
                    or bool(self.news_api_key.strip()),
                    "mode": self.research_provider_mode,
                },
                "macro": {
                    "configured": self.research_provider_mode == "mock"
                    or bool(self.macro_data_api_key.strip()),
                    "mode": self.research_provider_mode,
                },
                "llm": {
                    "configured": self.research_provider_mode == "mock"
                    or bool(self.gemini_api_key.strip()),
                    "mode": self.research_provider_mode,
                },
            },
            "auth_enabled": False,
            "macro_prompt_version": self.macro_prompt_version,
            "macro_regime_inference_enabled": self.macro_regime_inference_enabled,
            "single_user_local_warning": (
                "Running in local single-user development mode without authentication."
            ),
        }


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
