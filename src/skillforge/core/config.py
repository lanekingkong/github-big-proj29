"""Core configuration and settings management."""

from pathlib import Path
from typing import Optional, Literal
from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    """Application-wide settings with environment variable support."""

    # Application
    app_name: str = Field(default="SkillForge", alias="SKILLFORGE_APP_NAME")
    app_version: str = Field(default="0.1.0")
    debug: bool = Field(default=False, alias="SKILLFORGE_DEBUG")
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = Field(
        default="INFO", alias="SKILLFORGE_LOG_LEVEL"
    )

    # Data directory
    data_dir: Path = Field(
        default=Path.home() / ".skillforge",
        alias="SKILLFORGE_DATA_DIR",
    )

    # Database
    database_url: str = Field(
        default="sqlite:///skillforge.db",
        alias="SKILLFORGE_DATABASE_URL",
    )

    # Neo4j (knowledge graph)
    neo4j_uri: Optional[str] = Field(default=None, alias="SKILLFORGE_NEO4J_URI")
    neo4j_user: Optional[str] = Field(default="neo4j", alias="SKILLFORGE_NEO4J_USER")
    neo4j_password: Optional[str] = Field(
        default="password", alias="SKILLFORGE_NEO4J_PASSWORD"
    )

    # Redis
    redis_url: str = Field(
        default="redis://localhost:6379/0",
        alias="SKILLFORGE_REDIS_URL",
    )

    # API
    api_host: str = Field(default="127.0.0.1", alias="SKILLFORGE_API_HOST")
    api_port: int = Field(default=8000, alias="SKILLFORGE_API_PORT")

    # Security
    secret_key: str = Field(
        default="dev-secret-key-change-in-production",
        alias="SKILLFORGE_SECRET_KEY",
    )
    token_expire_minutes: int = Field(default=1440, alias="SKILLFORGE_TOKEN_EXPIRE")

    # Agent orchestration
    default_heartbeat_interval: int = Field(
        default=30, alias="SKILLFORGE_HEARTBEAT_INTERVAL"
    )
    max_concurrent_agents: int = Field(
        default=10, alias="SKILLFORGE_MAX_AGENTS"
    )
    task_timeout_seconds: int = Field(
        default=3600, alias="SKILLFORGE_TASK_TIMEOUT"
    )

    # AI providers
    openai_api_key: Optional[str] = Field(
        default=None, alias="OPENAI_API_KEY"
    )
    openai_base_url: Optional[str] = Field(
        default=None, alias="OPENAI_BASE_URL"
    )
    default_model: str = Field(
        default="gpt-4o", alias="SKILLFORGE_DEFAULT_MODEL"
    )

    # Embedding
    embedding_model: str = Field(
        default="text-embedding-3-small",
        alias="SKILLFORGE_EMBEDDING_MODEL",
    )
    embedding_dimensions: int = Field(
        default=1536, alias="SKILLFORGE_EMBEDDING_DIMS"
    )

    # Sandbox
    sandbox_enabled: bool = Field(
        default=True, alias="SKILLFORGE_SANDBOX_ENABLED"
    )
    sandbox_image: str = Field(
        default="skillforge/sandbox:latest",
        alias="SKILLFORGE_SANDBOX_IMAGE",
    )

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "case_sensitive": False,
    }


# Global settings singleton
settings = Settings()
