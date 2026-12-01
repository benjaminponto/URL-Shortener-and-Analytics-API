from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg2://postgres:postgres@localhost:5432/shortener"
    base_url: str = "http://localhost:8000"
    rate_limit_capacity: int = 20
    rate_limit_refill_per_sec: float = 1.0


settings = Settings()
