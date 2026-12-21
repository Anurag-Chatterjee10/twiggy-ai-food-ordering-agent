from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    DATABASE_URL: str
    SECRET_KEY: str
    LLM_PROVIDER: str = "gemini"
    LLM_API_KEY: str = ""
    LLM_MODEL: str = "gemini-3.8-flash"
    FRONTEND_URL: str = "http://localhost:5173"
    APP_URL: str = "http://localhost:8000"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 10080
    CONFIRMATION_EXPIRE_MINUTES: int = 5
    SIM_SPEED: float = 1.0
    NOW_OVERRIDE: str | None = None
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()
