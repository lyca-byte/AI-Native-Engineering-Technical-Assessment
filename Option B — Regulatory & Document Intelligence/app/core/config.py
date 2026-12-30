
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Centralized application configuration.

    Configuration values are loaded from environment variables
    or the project's .env file.
    """

    app_name: str = "Compliance Obligation Intelligence"
    app_env: str = "development"
    debug: bool = True
    database_url: str = "sqlite:///./compliance.db"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"
    )


settings = Settings()
