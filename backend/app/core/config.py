from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    app_name: str = "HybridGraphRAG"
    environment: str = "development"
    secret_key: str = "change-me"
    access_token_expire_minutes: int = 60
    database_url: str = "sqlite:///./graphintel.db"
    upload_dir: str = "./uploads"
    max_upload_mb: int = 30
    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"
    qdrant_url: str = "http://localhost:6333"
    qdrant_api_key: str = ""
    qdrant_collection: str = "graphintel_chunks"
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    embedding_dimension: int = 384
    neo4j_uri: str = "bolt://localhost:7687"
    neo4j_username: str = "neo4j"
    neo4j_password: str = "graphintel-dev-password"
    redis_url: str = "redis://localhost:6379/0"
    job_timeout_seconds: int = 1800
    evaluation_timeout_seconds: int = 7200
    code_version: str = "local"
    ragas_enabled: bool = True
    api_rate_limit_per_minute: int = 120
    cors_origins: str = "http://localhost:5173"
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()
