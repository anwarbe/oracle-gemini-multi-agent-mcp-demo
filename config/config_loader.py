"""Validated YAML configuration loader for Gemini Models and Oracle Database Topologies.

Provides zero-code portability across:
  1. Gemini model generations (2.5, 2.7, 3.1, 3.5, 4.0) via `config/model_config.yaml`.
  2. Any Oracle Database topology on Google Cloud (Autonomous AI Database, Exadata@GCP,
     Base Database Service CDB/PDB, or self-managed Oracle on GCE) via `config/database_config.yaml`.
  3. Shell-style environment variable interpolation `${VAR:-default}` with automatic
     loading of a local gitignored `.env` file when present.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

# ============================================================================
# Section 1: Configuration File Paths & Local `.env` Bootstrapping
# ============================================================================
CONFIG_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = CONFIG_DIR.parent
DEFAULT_MODEL_CONFIG_PATH = CONFIG_DIR / "model_config.yaml"
DEFAULT_DB_CONFIG_PATH = CONFIG_DIR / "database_config.yaml"

_ENV_PATTERN = re.compile(r"\$\{([A-Za-z0-9_]+)(?::-(.*?))?\}")
_DOTENV_LOADED = False


def _load_local_dotenv_once() -> None:
    """Load local gitignored `.env` overrides once without clobbering existing OS env vars."""
    global _DOTENV_LOADED
    if _DOTENV_LOADED:
        return
    _DOTENV_LOADED = True
    env_path = PROJECT_ROOT / ".env"
    if not env_path.exists():
        return
    try:
        from dotenv import load_dotenv  # type: ignore

        load_dotenv(env_path, override=False)
    except ImportError:
        pass


# ============================================================================
# Section 2: Environment Variable Expansion (`${VAR:-default}`)
# ============================================================================
def _expand_env_vars(value: Any) -> Any:
    """Recursively expand `${VAR:-default}` expressions in YAML strings, dicts, and lists."""
    if isinstance(value, str):
        def _replacer(match: re.Match[str]) -> str:
            var_name = match.group(1)
            default_val = match.group(2) if match.group(2) is not None else ""
            env_val = os.environ.get(var_name)
            return env_val if env_val is not None and env_val != "" else default_val

        return _ENV_PATTERN.sub(_replacer, value)
    if isinstance(value, dict):
        return {k: _expand_env_vars(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_expand_env_vars(item) for item in value]
    return value


# ============================================================================
# Section 3: Typed Configuration Data Models
# ============================================================================
@dataclass
class ModelProfile:
    """Configuration for a single Gemini model profile across all agent roles."""

    name: str
    description: str
    coordinator_model: str
    db_agent_model: str
    chart_agent_model: str
    web_agent_model: str
    temperature: float = 0.1
    top_p: float = 0.95
    max_output_tokens: int = 8192


@dataclass
class ModelConfig:
    """Top-level model configuration loaded from `config/model_config.yaml`."""

    active_profile: str
    profiles: Dict[str, ModelProfile] = field(default_factory=dict)

    def get_active(self) -> ModelProfile:
        """Return the currently active `ModelProfile`."""
        if self.active_profile not in self.profiles:
            available = ", ".join(sorted(self.profiles.keys()))
            raise KeyError(
                f"Active model profile '{self.active_profile}' not found in "
                f"model_config.yaml. Available profiles: {available}"
            )
        return self.profiles[self.active_profile]


@dataclass
class DatabaseConnectionProfile:
    """Configuration for a specific Oracle Database connection topology and schema."""

    name: str
    topology: str  # autonomous_db | exadata | basedb | gce
    db_version: str  # 19c | 21c | 23ai | 26ai
    username: str
    password: str = ""
    schema: str = "SPORTS_NFL"
    project_id: str = "your-gcp-project-id"
    project_number: str = "000000000000"
    region: str = "us-east4"
    adb_instance_id: Optional[str] = None
    gcp_secret_name: Optional[str] = None
    dsn: Optional[str] = None
    mtls_dsn: Optional[str] = None
    host: Optional[str] = None
    port: int = 1521
    service_name: Optional[str] = None
    protocol: str = "tcp"
    wallet_dir: Optional[str] = None
    wallet_password: Optional[str] = None
    min_pool_size: int = 1
    max_pool_size: int = 10

    def get_effective_dsn(self, use_mtls: bool = False) -> str:
        """Return the effective Oracle TNS or Easy Connect Plus string for any topology."""
        if use_mtls and self.mtls_dsn:
            return self.mtls_dsn
        if self.dsn:
            return self.dsn
        if self.host and self.service_name:
            proto = (self.protocol or "tcp").lower()
            if proto == "tcps":
                return f"tcps://{self.host}:{self.port}/{self.service_name}"
            return f"{self.host}:{self.port}/{self.service_name}"
        raise ValueError(
            f"Connection profile '{self.name}' ({self.topology}) must specify either "
            "`dsn` or (`host`, `port`, `service_name`)."
        )


@dataclass
class DatabaseConfig:
    """Top-level Oracle Database & Multi-MCP configuration from `config/database_config.yaml`."""

    active_connection: str
    active_mcp_backend: str
    default_schema: str
    allow_dml_mutations: bool
    require_audit_log_on_mutation: bool
    fallback_to_local_mirror_if_unreachable: bool
    local_mirror_sqlite_path: str
    domain_mirror_sqlite_paths: Dict[str, str] = field(default_factory=dict)
    schema_mcp_backends: Dict[str, str] = field(default_factory=dict)
    connections: Dict[str, DatabaseConnectionProfile] = field(default_factory=dict)
    mcp_backends: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    oracle_marketplace_a2a_agent: Dict[str, Any] = field(default_factory=dict)

    def get_active_connection(self) -> DatabaseConnectionProfile:
        """Return the active `DatabaseConnectionProfile`."""
        if self.active_connection not in self.connections:
            available = ", ".join(sorted(self.connections.keys()))
            raise KeyError(
                f"Active connection '{self.active_connection}' not found in "
                f"database_config.yaml. Available connections: {available}"
            )
        return self.connections[self.active_connection]


# ============================================================================
# Section 4: YAML Loaders & Public Convenience Accessors
# ============================================================================
def load_model_config(path: Optional[Path] = None) -> ModelConfig:
    """Load and validate `config/model_config.yaml` with env-var profile override support."""
    _load_local_dotenv_once()
    cfg_path = path or DEFAULT_MODEL_CONFIG_PATH
    with open(cfg_path, "r", encoding="utf-8") as fh:
        raw = yaml.safe_load(fh) or {}
    expanded = _expand_env_vars(raw)

    profiles: Dict[str, ModelProfile] = {}
    for name, pdata in expanded.get("profiles", {}).items():
        profiles[name] = ModelProfile(
            name=name,
            description=pdata.get("description", ""),
            coordinator_model=pdata["coordinator_model"],
            db_agent_model=pdata["db_agent_model"],
            chart_agent_model=pdata["chart_agent_model"],
            web_agent_model=pdata["web_agent_model"],
            temperature=float(pdata.get("temperature", 0.1)),
            top_p=float(pdata.get("top_p", 0.95)),
            max_output_tokens=int(pdata.get("max_output_tokens", 8192)),
        )

    # Support both the universal `ORACLE_AGENT_MODEL_PROFILE` and legacy `NFL_AGENT_MODEL_PROFILE`
    active_profile = (
        os.environ.get("ORACLE_AGENT_MODEL_PROFILE")
        or os.environ.get("NFL_AGENT_MODEL_PROFILE")
        or expanded.get("active_profile", "gemini_2_5_pro")
    )
    return ModelConfig(active_profile=active_profile, profiles=profiles)


def load_database_config(path: Optional[Path] = None) -> DatabaseConfig:
    """Load and validate `config/database_config.yaml` across all Oracle topologies & schemas."""
    _load_local_dotenv_once()
    cfg_path = path or DEFAULT_DB_CONFIG_PATH
    with open(cfg_path, "r", encoding="utf-8") as fh:
        raw = yaml.safe_load(fh) or {}
    expanded = _expand_env_vars(raw)

    default_project_id = os.environ.get("GOOGLE_CLOUD_PROJECT", "your-gcp-project-id")
    default_project_number = os.environ.get("GOOGLE_CLOUD_PROJECT_NUMBER", "000000000000")

    connections: Dict[str, DatabaseConnectionProfile] = {}
    for name, cdata in expanded.get("connections", {}).items():
        connections[name] = DatabaseConnectionProfile(
            name=name,
            topology=cdata.get("topology", "autonomous_db"),
            db_version=str(cdata.get("db_version", "26ai")),
            username=cdata.get("username", "APP_USER"),
            password=cdata.get("password", ""),
            schema=cdata.get("schema", expanded.get("default_schema", "SPORTS_NFL")),
            project_id=str(cdata.get("project_id", default_project_id)),
            project_number=str(cdata.get("project_number", default_project_number)),
            region=cdata.get("region", "us-east4"),
            adb_instance_id=cdata.get("adb_instance_id"),
            gcp_secret_name=cdata.get("gcp_secret_name"),
            dsn=cdata.get("dsn"),
            mtls_dsn=cdata.get("mtls_dsn"),
            host=cdata.get("host"),
            port=int(cdata.get("port", 1521)),
            service_name=cdata.get("service_name"),
            protocol=cdata.get("protocol", "tcp"),
            wallet_dir=cdata.get("wallet_dir") or None,
            wallet_password=cdata.get("wallet_password") or None,
            min_pool_size=int(cdata.get("min_pool_size", 1)),
            max_pool_size=int(cdata.get("max_pool_size", 10)),
        )

    return DatabaseConfig(
        active_connection=expanded.get("active_connection", "autonomous_db_26ai_us_east4"),
        active_mcp_backend=expanded.get("active_mcp_backend", "custom_fastmcp"),
        default_schema=expanded.get("default_schema", "SPORTS_NFL"),
        allow_dml_mutations=bool(expanded.get("allow_dml_mutations", True)),
        require_audit_log_on_mutation=bool(expanded.get("require_audit_log_on_mutation", True)),
        fallback_to_local_mirror_if_unreachable=(
            str(os.environ.get("ORACLE_ALLOW_SQLITE_FALLBACK", "")).lower() in ("1", "true", "yes")
            or bool(expanded.get("fallback_to_local_mirror_if_unreachable", False))
        ),
        local_mirror_sqlite_path=expanded.get(
            "local_mirror_sqlite_path", "data/nfl_oracle_mirror.sqlite"
        ),
        domain_mirror_sqlite_paths=expanded.get(
            "domain_mirror_sqlite_paths",
            {
                "SPORTS_NFL": "data/nfl_oracle_mirror.sqlite",
                "INDUSTRY_RETAIL": "data/retail_oracle_mirror.sqlite",
                "INDUSTRY_BANKING": "data/banking_oracle_mirror.sqlite",
                "INDUSTRY_HEALTHCARE": "data/healthcare_oracle_mirror.sqlite",
            },
        ),
        schema_mcp_backends=expanded.get(
            "schema_mcp_backends",
            {
                "SPORTS_NFL": "gcp_managed_oracle_mcp",
                "INDUSTRY_RETAIL": "custom_fastmcp",
                "INDUSTRY_BANKING": "oracle_ords_mcp",
                "INDUSTRY_HEALTHCARE": "mcp_toolbox_cloud_run",
            },
        ),
        connections=connections,
        mcp_backends=expanded.get("mcp_backends", {}),
        oracle_marketplace_a2a_agent=expanded.get("oracle_marketplace_a2a_agent", {}),
    )


def get_active_model_profile(path: Optional[Path] = None) -> ModelProfile:
    """Convenience helper returning the active `ModelProfile`."""
    return load_model_config(path).get_active()


def get_active_connection_profile(path: Optional[Path] = None) -> DatabaseConnectionProfile:
    """Convenience helper returning the active `DatabaseConnectionProfile`."""
    return load_database_config(path).get_active_connection()


def get_connection_profile(
    connection_name: str,
    path: Optional[Path] = None,
) -> DatabaseConnectionProfile:
    """Return a named `DatabaseConnectionProfile` from `config/database_config.yaml`."""
    cfg = load_database_config(path)
    if connection_name not in cfg.connections:
        available = ", ".join(sorted(cfg.connections.keys()))
        raise KeyError(
            f"Connection profile '{connection_name}' not found in database_config.yaml. "
            f"Available connections: {available}"
        )
    return cfg.connections[connection_name]
