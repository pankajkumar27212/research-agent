from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    tavily_api_key: str
    gemini_api_key: str
    model_name: str = "gemini-3.5-flash-lite"
    embedding_model: str = "gemini-embedding-001"
    embedding_dim: int = 768

    # comma-separated list of frontend URLs allowed to call the API
    allowed_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # demo protection, protects your free-tier quotas
    max_runs_per_ip_per_hour: int = 5
    max_runs_per_day: int = 100

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()