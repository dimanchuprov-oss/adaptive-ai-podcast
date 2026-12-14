from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "interactive-learning-podcast"
    app_env: str = "development"
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    database_url: str = "sqlite+aiosqlite:///./local.db"
    redis_url: str = "redis://localhost:6379/0"
    storage_backend: Literal["local", "s3"] = "local"
    local_storage_dir: str = "storage"
    s3_endpoint: str = "http://127.0.0.1:9000"
    s3_bucket: str = "course-materials"
    s3_access_key: str = "minio"
    s3_secret_key: str = "minio123"
    s3_region: str = "us-east-1"
    s3_addressing_style: str = "path"
    max_upload_size_bytes: int = 20 * 1024 * 1024
    llm_provider: str = "stub"
    stt_provider: str = "stub"
    tts_provider: str = "stub"
    ai_session_budget: float = 5.0
    yandex_cloud_folder_id: str = ""
    yandex_api_key: str = ""
    yandex_iam_token: str = ""
    yandex_speechkit_endpoint: str = "https://stt.api.cloud.yandex.net"
    yandex_gpt_model_uri: str = ""
    yandex_object_storage_endpoint: str = "https://storage.yandexcloud.net"
    cors_origins: list[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:3001",
        "http://127.0.0.1:3001",
    ]
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()
