"""Configuration settings for GetGSA application."""
import os
from typing import Optional
from pydantic_settings import BaseSettings
from pydantic import ConfigDict
from loguru import logger


class Settings(BaseSettings):
    """Application settings."""
    
    # OpenAI Configuration
    openai_api_key: str
    openai_model: str = "gpt-3.5-turbo"
    
    # Application Configuration
    app_name: str = "GetGSA"
    debug: bool = False
    log_level: str = "DEBUG"
    
    # Security Configuration
    max_input_size: int = 100000  # Maximum input size in characters
    rate_limit_per_minute: int = 60
    
    # Storage Configuration
    data_dir: str = "data"
    logs_dir: str = "logs"
    vector_store_path: str = "data/vector_store"
    
    # RAG Configuration
    embedding_model: str = "text-embedding-3-small"  # OpenAI embedding model
    chunk_size: int = 512
    chunk_overlap: int = 50
    max_chunks_to_retrieve: int = 5
    
    # Rule Pack Configuration
    enable_pricing_pack_v2: bool = False  # Enable advanced pricing rules (P1-P5)
    
    model_config = ConfigDict(
        env_file=".env",
        case_sensitive=False
    )


def get_settings() -> Settings:
    """Get application settings."""
    return Settings()


def setup_logging(settings: Settings):
    """Setup logging configuration using Loguru."""
    logger.remove()  # Remove default handler
    
    # Console logging
    logger.add(
        sink=lambda msg: print(msg, end=""),
        level=settings.log_level,
        format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>",
        colorize=True
    )
    
    # File logging [[memory:3540839]]
    os.makedirs(settings.logs_dir, exist_ok=True)
    logger.add(
        sink=f"{settings.logs_dir}/app.log",
        level="DEBUG",
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} - {message}",
        rotation="1 day",
        retention="30 days",
        compression="zip"
    )
    
    logger.info(f"Logging configured - Level: {settings.log_level}")
