import os
from pathlib import Path

# Project root directory
BASE_DIR = Path(__file__).resolve().parents[2]

class Settings:
    """Application configuration."""

    APP_NAME: str = "RiskLens"
    APP_VERSION: str = "0.1.0"
    APP_DESCRIPTION: str = (
        "Digital Wallet Fraud Risk Investigation System"
    )

    # Application environment
    ENVIRONMENT: str = os.getenv("RISK_LENS_ENV", "development")
    DEBUG: bool = ENVIRONMENT == "development"

    # Database configuration
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        f"sqlite:///{BASE_DIR / 'data' / 'risklens.db'}"
    )

    # Data directories
    RAW_DATA_DIR: Path = BASE_DIR / "data" / "raw"
    PROCESSED_DATA_DIR: Path = BASE_DIR / "data" / "processed"
    QUARANTINE_DATA_DIR: Path = BASE_DIR / "data" / "quarantine"

    # Application directories
    TEMPLATE_DIR: Path = BASE_DIR / "app" / "templates"
    STATIC_DIR: Path = BASE_DIR / "app" / "static"

settings = Settings()