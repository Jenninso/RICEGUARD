from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "RiceGuard AI"
    app_env: str = "development"
    secret_key: str = "change-this-to-a-long-random-secret"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 480
    database_url: str = "postgresql+psycopg2://postgres@127.0.0.1:5432/riceguard_db"
    cors_origins: str = "http://localhost:8000,http://127.0.0.1:8000"
    upload_dir: str = "backend/uploads"
    max_image_size_mb: int = 8
    allowed_image_types: str = "image/jpeg,image/jpg,image/png"
    ml_model_path: str = "ml/models/rice_model_v1.keras"
    ml_model_version: str = "rice_model_v1"
    ml_confidence_threshold: float = 0.70
    ml_input_size: int = 224
    device_api_key: str = "change-this-device-api-key"
    admin_full_name: str = "System Administrator"
    admin_username: str = "admin"
    admin_email: str = "admin@riceguard.local"
    admin_password: str = "ChangeMe123!"
    host: str = "0.0.0.0"
    port: int = 8000

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def cors_origin_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]

    @property
    def allowed_types(self) -> set[str]:
        return {item.strip() for item in self.allowed_image_types.split(",") if item.strip()}


@lru_cache
def get_settings() -> Settings:
    return Settings()
