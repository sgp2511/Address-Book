"""
Application configuration via environment variables.

Uses pydantic-settings to load values from the environment (or a .env file).
Sensible defaults are provided for local development.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central configuration for the Address Book API."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # --- Application ---
    APP_NAME: str = "Address Book API"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False

    # --- Database ---
    # Default uses an async SQLite driver; file is created next to the app.
    DATABASE_URL: str = "sqlite+aiosqlite:///./address_book.db"

    # --- Logging ---
    LOG_LEVEL: str = "INFO"


# Singleton instance importable throughout the app.
settings = Settings()
