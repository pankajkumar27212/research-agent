from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    tavily_api_key: str
    gemini_api_key: str
    model_name: str = "gemini-3.5-flash-lite"
    embedding_model: str = "gemini-embedding-001"
    embedding_dim: int = 768

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()