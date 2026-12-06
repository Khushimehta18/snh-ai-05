"""Settings read from environment variables, validated at startup."""
from typing import Any, Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    gemini_api_key: SecretStr | None = None
    api_token: SecretStr | None = Field(default=None, min_length=16)  # empty or unset means the API is open
    rate_limit_per_minute: int = Field(default=0, ge=0, le=1_000_000)  # requests per client per minute; 0 means off
    llm_provider: Literal["recorded", "gemini"] = "recorded"
    llm_model: str = "gemini-3.5-flash-lite"
    database_path: str = "trustchain.db"
    policy_config_path: str = ""  # empty means the packaged rules_v2.json as the default rules version
    confidence_config_path: str = ""  # empty means the packaged confidence_v1.json
    calibrator_config_path: str = ""  # empty means the packaged calibrator_v1.json
    audit_head_path: str = ""  # empty means <database_path>.audit-head; not used for an in-memory database
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    llm_timeout_seconds: float = Field(default=30.0, gt=0)

    @field_validator("api_token", mode="before")
    @classmethod
    def _empty_means_open(cls, v: Any) -> Any:
        return None if v is None or (isinstance(v, str) and not v.strip()) else v


def get_settings() -> Settings:
    return Settings()
