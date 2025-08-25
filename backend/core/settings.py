import os
from pydantic_settings  import BaseSettings
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = APP_DIR                           
FONTS_DIR = (BACKEND_DIR / "fonts")
FONTS_DIR.mkdir(parents=True, exist_ok=True)

class Settings(BaseSettings):
    OPENAI_API_KEY: str | None = 'REMOVED_KEY'
    OPENAI_ENDPOINT: str | None = 'REMOVED_ENDPOINT'
    OPENAI_API_VERSION: str = '2024-04-01-preview'
    CORS_ORIGINS: list[str] = ["*"]

settings = Settings()