from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Literal
import os

class Settings(BaseSettings):
    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5432
    POSTGRES_DB: str = "query_optimizer_db"
    POSTGRES_USER: str = "postgres"
    POSTGRES_PASSWORD: str = "admin"

    QUERY_TIMEOUT_MS: int = 15000
    MAX_RESULT_ROWS: int = 500
    READ_ONLY_ENFORCEMENT: bool = True

    BENCHMARK_WARMUP_RUNS: int = 5
    BENCHMARK_MEASURED_RUNS: int = 20
    REGRESSION_THRESHOLD_PERCENT: float = 10.0
    CACHE_POLICY: Literal["warm", "cold"] = "warm"

    model_config = SettingsConfigDict(
        env_file=os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env"),
        env_file_encoding="utf-8",
        extra="ignore"
    )

    @property
    def connection_uri(self) -> str:
        return f"postgresql://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"

settings = Settings()
