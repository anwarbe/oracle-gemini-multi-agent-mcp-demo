"""Configuration package for the Oracle + Gemini Enterprise Multi-Agent NFL Platform."""

from config.config_loader import (
    DatabaseConfig,
    DatabaseConnectionProfile,
    ModelConfig,
    ModelProfile,
    get_active_connection_profile,
    get_active_model_profile,
    load_database_config,
    load_model_config,
)

__all__ = [
    "DatabaseConfig",
    "DatabaseConnectionProfile",
    "ModelConfig",
    "ModelProfile",
    "get_active_connection_profile",
    "get_active_model_profile",
    "load_database_config",
    "load_model_config",
]
