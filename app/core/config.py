from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # App
    APP_NAME: str = "Pingo AI API"
    DEBUG: bool = True
    API_V1_PREFIX: str = "/api/v1"

    # Database
    DATABASE_URL: str = "sqlite:///./pingo_ai.db"

    # JWT
    SECRET_KEY: str = "CHANGE_ME_super_secret_key_replace_in_production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 30

    # AI Provider
    AI_PROVIDER_API_KEY: str = ""
    AI_PROVIDER_BASE_URL: str = "https://api.openai.com/v1"
    AI_MODEL: str = "gpt-4o-mini"

    # Apple IAP
    APPLE_SHARED_SECRET: str = ""
    APPLE_VERIFY_RECEIPT_URL_PROD: str = "https://buy.itunes.apple.com/verifyReceipt"
    APPLE_VERIFY_RECEIPT_URL_SANDBOX: str = "https://sandbox.itunes.apple.com/verifyReceipt"

    # Google Play IAP
    GOOGLE_PLAY_PACKAGE_NAME: str = "ai.pingo.app"
    GOOGLE_SERVICE_ACCOUNT_JSON_PATH: str = ""


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
