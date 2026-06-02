"""Application settings.

All external integrations degrade gracefully: if a provider key is absent the
system falls back to a deterministic stub so the full funnel runs end-to-end
with *zero* secrets (the Pareto team can validate immediately). Selecting an
LLM provider and adding its key unlocks full-fidelity copy and reasoning.
"""
from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"), env_file_encoding="utf-8", extra="ignore"
    )

    # --- Core ---
    app_name: str = "Vigil Funnel Agent"
    environment: str = "local"
    database_url: str = "postgresql+psycopg://vigil:vigil@localhost:5432/vigil"
    redis_url: str = "redis://localhost:6379/0"
    worker_beat_enabled: bool = True

    # Password that gates the monitoring dashboard (case requires password-protection).
    dashboard_password: str = "vigil-summit-2026"
    cors_origins: str = "http://localhost:3000,http://localhost:3001"

    # --- LLM ---
    llm_provider: Literal["claude", "openrouter"] = "claude"
    anthropic_api_key: str | None = None
    model_fast: str = "claude-sonnet-4-6"          # cadence copy + intent classification
    model_smart: str = "claude-opus-4-8"           # enrichment synthesis + scoring
    openrouter_api_key: str | None = None
    openrouter_model_fast: str = "deepseek/deepseek-v4-flash"   # cadence copy + intent
    openrouter_model_smart: str = "deepseek/deepseek-v4-flash"  # enrichment synthesis
    # Judge kept SEPARATE from the subject model (avoids self-evaluation bias).
    openrouter_judge_model: str = "deepseek/deepseek-v4-flash"  # G-Eval judge
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    openrouter_site_url: str | None = None
    openrouter_app_name: str = "Vigil Funnel Agent"
    llm_max_tokens: int = 1024
    llm_timeout_seconds: float = 30.0

    # --- Embeddings (Gemini) ---
    gemini_api_key: str | None = None
    embed_model: str = "gemini-embedding-2"
    embed_dim: int = 3072  # Gemini Embedding 2 default dimension; hash fallback mirrors it
    gemini_embed_base_url: str = "https://generativelanguage.googleapis.com/v1beta"

    # --- Observability — Langfuse (optional) ---
    langfuse_public_key: str | None = None
    langfuse_secret_key: str | None = None
    langfuse_host: str = "https://cloud.langfuse.com"

    # --- Channels: email (mock|smtp) ---
    email_provider: Literal["mock", "smtp"] = "mock"
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_use_tls: bool = True
    smtp_use_ssl: bool = False
    smtp_timeout_seconds: float = 20.0
    smtp_user: str | None = None
    smtp_password: str | None = None
    email_from: str | None = None  # defaults to smtp_user when unset
    smtp_test_recipients: str = ""

    # --- Channels: WhatsApp (mock|meta|evolution) ---
    whatsapp_provider: Literal["mock", "meta", "evolution"] = "mock"
    whatsapp_access_token: str | None = None
    whatsapp_phone_number_id: str | None = None
    whatsapp_verify_token: str = "vigil-verify"
    whatsapp_api_version: str = "v22.0"
    whatsapp_template: str = "hello_world"
    whatsapp_test_mode: bool = False
    whatsapp_allowed_numbers: str = ""

    # --- Channels: WhatsApp via Evolution API ---
    evolution_api_url: str = "http://localhost:8080"
    evolution_api_key: str | None = None
    evolution_instance_name: str = "vigil-funnel"
    evolution_timeout_seconds: float = 30.0
    evolution_message_delay_ms: int = 1000

    @property
    def observability_live(self) -> bool:
        return bool(self.langfuse_public_key and self.langfuse_secret_key)

    @field_validator("llm_provider", mode="before")
    @classmethod
    def normalize_llm_provider(cls, value: object) -> object:
        if not isinstance(value, str):
            return value
        provider = value.strip().lower()
        aliases = {
            "anthropic": "claude",
            "open-router": "openrouter",
            "openrouterai": "openrouter",
        }
        return aliases.get(provider, provider)

    @field_validator("email_provider", "whatsapp_provider", mode="before")
    @classmethod
    def normalize_channel_provider(cls, value: object) -> object:
        if not isinstance(value, str):
            return value
        return value.strip().lower()

    @property
    def llm_live(self) -> bool:
        if self.llm_provider == "openrouter":
            return bool(self.openrouter_api_key)
        return bool(self.anthropic_api_key)

    def llm_model(self, *, smart: bool = False) -> str:
        if self.llm_provider == "openrouter":
            return self.openrouter_model_smart if smart else self.openrouter_model_fast
        return self.model_smart if smart else self.model_fast

    def judge_model(self) -> str:
        """Model used by the G-Eval judge — kept separate from the subject model."""
        if self.llm_provider == "openrouter":
            return self.openrouter_judge_model
        return self.model_smart

    @property
    def embeddings_live(self) -> bool:
        return bool(self.gemini_api_key)


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
