from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    app_name: str = "interactive-learning-podcast"
    app_env: str = "development"
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    database_url: str = "sqlite+aiosqlite:///./local.db"
    redis_url: str = "redis://localhost:6379/0"
    llm_provider: str = "stub"
    stt_provider: str = "stub"
    tts_provider: str = "stub"
    ai_session_budget: float = 5.0
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()
