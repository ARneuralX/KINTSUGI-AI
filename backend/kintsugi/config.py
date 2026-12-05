"""Application configuration."""
import os
from functools import lru_cache
from typing import Literal

from pydantic import BaseModel, Field


def _env_bool(name: str, default: bool = True) -> bool:
    """Read a boolean setting from the environment."""
    return os.getenv(name, str(default).lower()).lower() == "true"


class Settings(BaseModel):
    """Environment-backed service settings."""
    database_path: str = Field(
        default_factory=lambda: os.getenv("KINTSUGI_DATABASE_PATH", "kintsugi.db")
    )
    api_key: str | None = Field(default_factory=lambda: os.getenv("KINTSUGI_API_KEY"))
    anthropic_api_key: str | None = Field(default_factory=lambda: os.getenv("ANTHROPIC_API_KEY"))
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
        return "HYBRID" if self.anthropic_api_key else "SIM"


@lru_cache
def get_settings() -> Settings:
    """Return cached settings."""
    return Settings()
