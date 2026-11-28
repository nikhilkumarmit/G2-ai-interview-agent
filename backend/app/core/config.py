from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_DIR = Path(__file__).resolve().parents[2]
ENV_FILE = BACKEND_DIR / ".env"


class Settings(BaseSettings):

    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"
    )

    # Application
    app_name: str = "AI Mock Interview Coach"
    app_env: str = "development"
    debug: bool = True

    # Groq LLM
    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-20b"

    # PostgreSQL
    database_url: str = (
        "postgresql+psycopg://interview_user:"
        "local_dev_password_change_me@localhost:5433/interview_coach"
    )

    # ChromaDB and embeddings
    chroma_url: str = "http://localhost:8000"
    embedding_model: str = (
        "sentence-transformers/all-MiniLM-L6-v2"
    )

    # Frontend CORS
    cors_origins: str = (
        "http://localhost:5173,"
        "http://127.0.0.1:5173"
    )

    # Document uploads
    upload_dir: str = "uploads"
    max_upload_size_mb: int = 10

    # Interview configuration
    interview_duration_minutes: int = 30
    max_follow_up_questions: int = 2

    @property
    def cors_origins_list(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.cors_origins.split(",")
            if origin.strip()
        ]


settings = Settings()