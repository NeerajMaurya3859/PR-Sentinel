"""All settings come from environment variables."""
from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(".env", "../.env"), extra="ignore",
                                      env_ignore_empty=True)

    database_url: str
    redis_url: str
    # SecretStr keeps the value out of logs and tracebacks.
    github_webhook_secret: SecretStr = Field(min_length=16)

    # Only the worker needs these.
    github_app_id: str | None = None
    github_private_key_b64: SecretStr | None = None

    # AI review is off unless a model and URL are set. Changed code is sent to this server.
    llm_base_url: str | None = None
    llm_model: str | None = None
    llm_api_key: SecretStr | None = None
    llm_input_usd_per_mtok: float | None = None  # optional, for cost tracking
    llm_output_usd_per_mtok: float | None = None

    # Dashboard login with the GitHub App's own "Login with GitHub" (user authorization).
    github_client_id: str | None = None
    github_client_secret: SecretStr | None = None
    # Where the browser reaches the dashboard. Used for the OAuth callback and cookie flags.
    public_url: str = "http://localhost:5173"
    session_hours: int = 8
    #comma-separated numeric GitHub user IDs allowed to access product-wide analytics.
    admin_github_user_ids:str=""
    
    max_webhook_bytes: int = 5 * 1024 * 1024
    # Bump when the analysis logic changes, so old commits can be re-analysed.
    analysis_version: str = "1"
    # A run stuck in "running" longer than this is assumed to have lost its worker.
    stale_run_seconds: int = 900


@lru_cache
def get_settings() -> Settings:
    return Settings()
