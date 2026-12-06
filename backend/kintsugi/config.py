"""Application configuration."""

import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field


def load_env_file(path: Path | None = None) -> None:
    """Load simple KEY=VALUE settings without overriding the process environment."""
    env_path = path or Path(__file__).resolve().parents[1] / ".env"
    try:
        lines = env_path.read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        return
    for line in lines:
        value = line.strip()
        if not value or value.startswith("#") or "=" not in value:
            continue
        key, item = value.split("=", 1)
        key, item = key.strip(), item.strip()
        if not key or key in os.environ:
            continue
        if len(item) >= 2 and item[0] == item[-1] and item[0] in {"'", '"'}:
            item = item[1:-1]
        os.environ[key] = item


def _llm_provider() -> str | None:
    selected = os.getenv("LLM_PROVIDER", "").strip().lower()
    if selected in {"gemini", "openai", "anthropic", "openai_compat"}:
        return selected
    if os.getenv("ANTHROPIC_API_KEY"):
        return "anthropic"
    if os.getenv("LLM_API_KEY") and os.getenv("LLM_BASE_URL"):
        return "openai_compat"
    return None


def _llm_model() -> str | None:
    configured = os.getenv("LLM_MODEL")
    if configured:
        return configured
    provider = _llm_provider()
    if provider == "anthropic":
        return "claude-haiku-5-5"
    if provider == "gemini":
        return "gemini-3.8-flash"
    return None


def _llm_base_url() -> str | None:
    configured = os.getenv("LLM_BASE_URL")
    if configured:
        return configured
    return (
        "https://generativelanguage.googleapis.com/v1beta/openai"
        if _llm_provider() == "gemini"
        else None
    )


def _env_bool(name: str, default: bool = True) -> bool:
    """Read a boolean setting from the environment."""
    return os.getenv(name, str(default).lower()).strip().lower() in {"true", "1", "yes", "on"}


class Settings(BaseModel):
    """Environment-backed service settings."""

    database_path: str = Field(
        default_factory=lambda: os.getenv("KINTSUGI_DATABASE_PATH", "kintsugi.db")
    )
    api_key: str | None = Field(default_factory=lambda: os.getenv("KINTSUGI_API_KEY"))
    anthropic_api_key: str | None = Field(default_factory=lambda: os.getenv("ANTHROPIC_API_KEY"))
    llm_provider: Literal["gemini", "openai", "anthropic", "openai_compat"] | None = Field(
        default_factory=lambda: _llm_provider()  # type: ignore[arg-type]
    )
    llm_api_key: str | None = Field(default_factory=lambda: os.getenv("LLM_API_KEY"))
    llm_base_url: str | None = Field(default_factory=_llm_base_url)
    llm_model: str | None = Field(default_factory=_llm_model)
    llm_timeout: float = Field(
        default_factory=lambda: min(120.0, max(0.1, float(os.getenv("LLM_TIMEOUT", "30"))))
    )
    llm_max_calls_per_run: int = Field(
        default_factory=lambda: int(os.getenv("LLM_MAX_CALLS_PER_RUN", "120"))
    )
    llm_cache: bool = Field(default_factory=lambda: _env_bool("LLM_CACHE"))
    llm_cache_dir: str = Field(default_factory=lambda: os.getenv("LLM_CACHE_DIR", ".llm_cache"))
    requested_mode: Literal["SIM", "LLM", "HYBRID"] | None = Field(
        default_factory=lambda: os.getenv("KINTSUGI_MODE")  # type: ignore[arg-type]
    )
    cors_origins: str = Field(default_factory=lambda: os.getenv("KINTSUGI_CORS_ORIGINS", "*"))
    enable_policy_nl: bool = Field(default_factory=lambda: _env_bool("KINTSUGI_ENABLE_POLICY_NL"))
    enable_policy_discovery: bool = Field(
        default_factory=lambda: _env_bool("KINTSUGI_ENABLE_POLICY_DISCOVERY")
    )
    enable_adversary: bool = Field(default_factory=lambda: _env_bool("KINTSUGI_ENABLE_ADVERSARY"))
    enable_forge: bool = Field(default_factory=lambda: _env_bool("KINTSUGI_ENABLE_FORGE"))
    enable_judge_llm: bool = Field(default_factory=lambda: _env_bool("KINTSUGI_ENABLE_JUDGE_LLM"))
    enable_memory: bool = Field(default_factory=lambda: _env_bool("KINTSUGI_ENABLE_MEMORY"))
    enable_shield: bool = Field(default_factory=lambda: _env_bool("KINTSUGI_ENABLE_SHIELD"))
    enable_mcp_proxy: bool = Field(default_factory=lambda: _env_bool("KINTSUGI_ENABLE_MCP_PROXY"))
    enable_approval: bool = Field(default_factory=lambda: _env_bool("KINTSUGI_ENABLE_APPROVAL"))
    enable_fork: bool = Field(default_factory=lambda: _env_bool("KINTSUGI_ENABLE_FORK"))
    enable_demo: bool = Field(default_factory=lambda: _env_bool("KINTSUGI_ENABLE_DEMO"))

    @property
    def default_mode(self) -> str:
        if self.requested_mode:
            return self.requested_mode
        return "SIM"

    @property
    def llm_configured(self) -> bool:
        if self.llm_provider == "anthropic":
            return bool(self.anthropic_api_key and self.llm_model)
        if self.llm_provider in {"gemini", "openai", "openai_compat"}:
            return bool(self.llm_api_key and self.llm_base_url and self.llm_model)
        return False

    @property
    def llm_label(self) -> str | None:
        return {
            "gemini": "Gemini",
            "openai": "OpenAI",
            "anthropic": "Anthropic",
            "openai_compat": "Custom",
        }.get(self.llm_provider or "")


@lru_cache
def get_settings() -> Settings:
    """Return cached settings."""
    return Settings()
