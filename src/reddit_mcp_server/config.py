from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = Field(default="dev", alias="APP_ENV")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")

    reddit_client_id: str = Field(default="", alias="REDDIT_CLIENT_ID")
    reddit_client_secret: str = Field(default="", alias="REDDIT_CLIENT_SECRET")
    reddit_redirect_uri: str = Field(
        default="http://localhost:8080/auth/reddit/callback",
        alias="REDDIT_REDIRECT_URI",
    )
    reddit_user_agent: str = Field(
        default="python:reddit-mcp-server:v0.1.0 (by /u/example)",
        alias="REDDIT_USER_AGENT",
    )

    oauth_authorize_url: str = Field(
        default="https://www.reddit.com/api/v1/authorize",
        alias="REDDIT_OAUTH_AUTHORIZE_URL",
    )
    oauth_token_url: str = Field(
        default="https://www.reddit.com/api/v1/access_token",
        alias="REDDIT_OAUTH_TOKEN_URL",
    )
    reddit_api_base_url: str = Field(
        default="https://oauth.reddit.com",
        alias="REDDIT_API_BASE_URL",
    )

    mcp_host: str = Field(default="127.0.0.1", alias="MCP_HOST")
    mcp_port: int = Field(default=8000, alias="MCP_PORT")
    mcp_mount_path: str = Field(default="/", alias="MCP_MOUNT_PATH")

    write_require_confirmation: bool = Field(
        default=True,
        alias="WRITE_REQUIRE_CONFIRMATION",
    )
    automation_disclosure_enabled: bool = Field(
        default=True,
        alias="AUTOMATION_DISCLOSURE_ENABLED",
    )
    automation_disclosure_text: str = Field(
        default="Built with AI, shared with care.",
        alias="AUTOMATION_DISCLOSURE_TEXT",
    )

    default_timeout_seconds: float = Field(default=15.0, alias="DEFAULT_TIMEOUT_SECONDS")
    default_rate_limit_per_minute: int = Field(default=60, alias="DEFAULT_RATE_LIMIT_PER_MINUTE")


def get_settings() -> Settings:
    return Settings()
