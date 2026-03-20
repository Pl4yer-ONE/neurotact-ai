"""NeuroTact configuration — loaded from .env file."""
from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    # Server
    app_name: str = "NeuroTact"
    debug: bool = True
    host: str = "0.0.0.0"
    port: int = 8000

    # Database
    database_url: str = "postgresql+asyncpg://nt_user:nt_pass@localhost:5432/neurotact"
    database_url_sync: str = "postgresql://nt_user:nt_pass@localhost:5432/neurotact"

    # Redis
    redis_url: str = "redis://localhost:6379"

    # External APIs
    steam_api_key: str = ""
    faceit_api_key: str = ""

    # LLM
    llm_provider: str = "ollama"
    ollama_model: str = "mistral"
    ollama_base_url: str = "http://localhost:11434"
    anthropic_api_key: str = ""

    # GSI
    gsi_auth_token: str = "neurotact_secret"

    # Demo storage
    demo_upload_dir: str = "./uploads/demos"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


@lru_cache()
def get_settings() -> Settings:
    return Settings()
