"""Universal Multi-MCP Backend Router for Oracle Databases on Google Cloud.

Supports 5 Live MCP Server Mechanisms (+ optional SQLcl demo mode) across
multiple Oracle Database topologies (Autonomous AI Database 26ai, Base Database
Service 26ai, Exadata Database@Google Cloud, and Oracle Database on GCE) and
multiple enterprise industry schemas (`INDUSTRY_RETAIL`, `INDUSTRY_BANKING`,
`INDUSTRY_HEALTHCARE`, `SPORTS_NFL`, or any custom Oracle schema):

  1. `gcp_managed_oracle_mcp`:
     Google Cloud Managed Oracle Database MCP (`https://oracledatabase.googleapis.com/mcp`,
     `database_connection_executesql` over Private Service Connect Interfaces).
  2. `oracle_ords_mcp`:
     Oracle REST Data Services (ORDS) REST-Enabled SQL over HTTPS (`443` / `8443`) —
     L7 WAF (Google Cloud Armor / Apigee) inspectable with ZERO SQL*Net (`1521`) exposure.
  3. `custom_fastmcp`:
     In-process Python FastMCP + `python-oracledb` Thin Mode (Walletless TLS / Direct TCP).
  4. `mcp_toolbox_cloud_run`:
     Google Cloud MCP Toolbox for Databases deployed on IAM-authenticated Cloud Run
     with Direct VPC Egress to private Oracle BaseDB and GCE instances.
  5. `oracle_db_mcp_java_toolkit`:
     Official Oracle DB MCP Java Toolkit (`ojdbc17` + MCP Streamable HTTP) over HTTPS TLS
     with Bearer token authentication and a least-privilege read-only tool allowlist
     (`read-query,db-ping,explain-plan`).
  6. `oracle_sqlcl_mcp`:
     Official Oracle SQLcl MCP Server (`sql -mcp`) retained as an optional demo/comparison
     backend over private VPC egress.
"""

from __future__ import annotations

import base64
import csv
import io
import json
import logging
import math
import os
import re
import threading
import time
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

import requests

from config.config_loader import load_database_config

logger = logging.getLogger(__name__)

# ============================================================================
# Section 1: Security Validators (Oracle Identifiers & HTTPS Endpoint Enforcement)
# ============================================================================
_ORACLE_IDENTIFIER_RE = re.compile(r"^[A-Z][A-Z0-9_$#]{0,127}$")


def validate_oracle_identifier(identifier: str, label: str = "identifier") -> str:
    """Validate and normalize an unquoted Oracle schema/table identifier to prevent SQL injection."""
    norm = (identifier or "").strip().upper()
    if not _ORACLE_IDENTIFIER_RE.fullmatch(norm):
        raise ValueError(
            f"Invalid Oracle {label} {identifier!r}. Must match ^[A-Z][A-Z0-9_$#]{{0,127}}$."
        )
    return norm


def _require_https_url(url: str, label: str = "MCP endpoint") -> str:
    """Reject non-HTTPS endpoints (e.g., `http://`, `file://`) to prevent SSRF and credential leaks."""
    parsed = urlparse((url or "").strip())
    if parsed.scheme != "https" or not parsed.netloc:
        raise ValueError(f"{label} must use HTTPS with a valid hostname, got: {url!r}")
    return url.rstrip("/")


# ============================================================================
# Section 2: Configurable Endpoint & Routing Metadata
# ============================================================================
GCP_MANAGED_ORACLE_MCP_URL = "https://oracledatabase.googleapis.com/mcp"

CLOUD_RUN_TOOLBOX_BASE_URL = os.environ.get(
    "ORACLE_GCE_TOOLBOX_MCP_URL",
    "https://oracle-mcp-gateway-000000000000.us-east4.run.app",
).rstrip("/")
JAVA_TOOLKIT_MCP_URL = os.environ.get(
    "ORACLE_JAVA_MCP_TOOLKIT_URL",
    f"{CLOUD_RUN_TOOLBOX_BASE_URL}/java-mcp/mcp",
).rstrip("/")
ADB_ORDS_BASE_URL = os.environ.get(
    "ORACLE_ADB_ORDS_BASE_URL",
    "https://your-adb-ords-host.adb.your-oci-region.oraclecloudapps.com/ords",
).rstrip("/")
GCE_ORDS_BASE_URL = os.environ.get(
    "ORACLE_GCE_ORDS_BASE_URL",
    f"{CLOUD_RUN_TOOLBOX_BASE_URL}/ords",
).rstrip("/")

# Schema -> database runtime user map (overridable via `config/database_config.yaml`)
SCHEMA_TO_DB_USER: Dict[str, str] = {
    "SPORTS_NFL": "SPORTS_NFL_APP",
    "INDUSTRY_RETAIL": "INDUSTRY_RETAIL_APP",
    "INDUSTRY_BANKING": "INDUSTRY_BANKING_APP",
    "INDUSTRY_HEALTHCARE": "INDUSTRY_HEALTHCARE_APP",
}

# Human-readable labels & compact UI badges for each MCP mechanism
MCP_BACKEND_LABELS: Dict[str, str] = {
    "gcp_managed_oracle_mcp": "Google Cloud Managed Oracle DB MCP (oracledatabase.googleapis.com/mcp)",
    "oracle_ords_mcp": "Oracle ORDS HTTPS REST-Enabled SQL MCP (L7 WAF Inspectable, Zero SQL*Net Exposure)",
    "custom_fastmcp": "Custom Python FastMCP + python-oracledb Thin Mode",
    "mcp_toolbox_cloud_run": "Google Cloud MCP Toolbox for Databases (Cloud Run Direct VPC Egress)",
    "oracle_db_mcp_java_toolkit": "Oracle DB MCP Java Toolkit (HTTPS TLS + Bearer Auth + Read-Only Tool Allowlist)",
    "oracle_sqlcl_mcp": "Official Oracle SQLcl MCP Server (sql -mcp — Optional Demo Mode)",
}

MCP_BACKEND_SHORT_BADGES: Dict[str, str] = {
    "gcp_managed_oracle_mcp": "Google Cloud Managed Oracle MCP",
    "oracle_ords_mcp": "Oracle ORDS HTTPS MCP",
    "custom_fastmcp": "FastMCP + python-oracledb",
    "mcp_toolbox_cloud_run": "MCP Toolbox on Cloud Run",
    "oracle_db_mcp_java_toolkit": "Oracle DB MCP Java Toolkit",
    "oracle_sqlcl_mcp": "Oracle SQLcl MCP (sql -mcp)",
}

# Default MCP backend per schema (demonstrates all 5 live MCP mechanisms concurrently)
DEFAULT_SCHEMA_MCP_BACKENDS: Dict[str, str] = {
    "SPORTS_NFL": "gcp_managed_oracle_mcp",
    "INDUSTRY_RETAIL": "custom_fastmcp",
    "INDUSTRY_BANKING": "oracle_ords_mcp",
    "INDUSTRY_HEALTHCARE": "mcp_toolbox_cloud_run",
}

# Runtime per-schema backend override map (modifiable via `set_schema_mcp_backend`)
_RUNTIME_SCHEMA_MCP_OVERRIDES: Dict[str, str] = {}

# Short-lived in-memory auth & session caches to minimize round-trip overhead
_OAUTH_TOKEN_CACHE: Dict[str, Any] = {"token": None, "expires_at": 0.0}
_OIDC_TOKEN_CACHE: Dict[str, Any] = {"token": None, "expires_at": 0.0}
_SECRET_CACHE: Dict[str, str] = {}
_JAVA_TOOLKIT_SESSIONS: Dict[str, str] = {}
_JAVA_TOOLKIT_SESSION_LOCK = threading.Lock()


def _resolve_toolbox_base_url() -> str:
    """Resolve the active Cloud Run MCP gateway base URL from env or `database_config.yaml`."""
    env_url = os.environ.get("ORACLE_GCE_TOOLBOX_MCP_URL")
    if env_url:
        return env_url.rstrip("/")
    cfg = load_database_config()
    tb_ep = cfg.mcp_backends.get("mcp_toolbox_cloud_run", {}).get("endpoint", "")
    if tb_ep.endswith("/mcp"):
        return tb_ep[:-4].rstrip("/")
    return CLOUD_RUN_TOOLBOX_BASE_URL


def _resolve_gcp_db_connection(schema: str) -> Optional[str]:
    """Resolve the Google Cloud `DatabaseConnection` resource name for `schema`."""
    norm_schema = validate_oracle_identifier(schema, "schema")
    env_override = os.environ.get(f"ORACLE_GCP_CONN_{norm_schema}")
    if env_override:
        return env_override.strip()
    cfg = load_database_config()
    conns = cfg.mcp_backends.get("gcp_managed_oracle_mcp", {}).get("database_connections", {})
    return conns.get(norm_schema)


def _resolve_ords_endpoint(schema: str) -> Optional[str]:
    """Resolve the ORDS HTTPS REST-Enabled SQL endpoint for `schema`."""
    norm_schema = validate_oracle_identifier(schema, "schema")
    cfg = load_database_config()
    endpoints = cfg.mcp_backends.get("oracle_ords_mcp", {}).get("endpoints", {})
    if norm_schema in endpoints:
        return endpoints[norm_schema]
    # Support custom schemas seamlessly using the configured ADB ORDS base URL
    base = os.environ.get("ORACLE_ADB_ORDS_BASE_URL", ADB_ORDS_BASE_URL).rstrip("/")
    return f"{base}/{norm_schema.lower()}_app/_/sql"


def _resolve_sqlcl_connection(schema: str) -> str:
    """Resolve the saved SQLcl connection alias for `schema`."""
    norm_schema = validate_oracle_identifier(schema, "schema")
    cfg = load_database_config()
    conns = cfg.mcp_backends.get("oracle_sqlcl_mcp", {}).get("connections", {})
    return conns.get(norm_schema, f"{norm_schema.lower()}_app")


# ============================================================================
# Section 3: Per-Schema MCP Backend Routing & Runtime Switching
# ============================================================================
def get_active_mcp_backend_for_schema(
    schema: str,
    query_mode: str = "default",
    config_mapping: Optional[Dict[str, str]] = None,
) -> str:
    """Resolve the active MCP backend for any Oracle schema (`schema`).

    Routing precedence:
      1. Runtime override set via `set_schema_mcp_backend(...)`
      2. Environment variable `ORACLE_MCP_BACKEND_<SCHEMA>`
      3. For `INDUSTRY_HEALTHCARE` ad-hoc SQL (`query_mode='adhoc_sql'`), routes to
         `oracle_db_mcp_java_toolkit` (least-privilege read-only tool allowlist)
      4. `schema_mcp_backends` in `config/database_config.yaml`
      5. `DEFAULT_SCHEMA_MCP_BACKENDS` (falls back to `custom_fastmcp` for custom schemas)
    """
    norm_schema = (schema or "SPORTS_NFL").strip().upper()
    if norm_schema in _RUNTIME_SCHEMA_MCP_OVERRIDES:
        return _RUNTIME_SCHEMA_MCP_OVERRIDES[norm_schema]

    env_override = os.environ.get(f"ORACLE_MCP_BACKEND_{norm_schema}")
    if env_override and env_override.strip() in MCP_BACKEND_LABELS:
        return env_override.strip()

    if norm_schema == "INDUSTRY_HEALTHCARE" and query_mode == "adhoc_sql":
        return "oracle_db_mcp_java_toolkit"

    if config_mapping and norm_schema in config_mapping:
        candidate = config_mapping[norm_schema]
        if candidate in MCP_BACKEND_LABELS:
            return candidate

    return DEFAULT_SCHEMA_MCP_BACKENDS.get(norm_schema, "custom_fastmcp")


def set_runtime_schema_mcp_backend(schema: str, mcp_backend: str) -> str:
    """Set or reset the runtime MCP backend override for `schema`."""
    norm_schema = validate_oracle_identifier(schema or "INDUSTRY_HEALTHCARE", "schema")
    norm_backend = (mcp_backend or "").strip().lower()
    if norm_backend in ("default", "auto", "both", "reset"):
        _RUNTIME_SCHEMA_MCP_OVERRIDES.pop(norm_schema, None)
        return get_active_mcp_backend_for_schema(norm_schema)
    if norm_backend not in MCP_BACKEND_LABELS:
        raise ValueError(
            f"Unsupported MCP backend '{mcp_backend}'. Choose from: "
            f"{sorted(list(MCP_BACKEND_LABELS.keys()) + ['both'])}"
        )
    _RUNTIME_SCHEMA_MCP_OVERRIDES[norm_schema] = norm_backend
    return norm_backend


# ============================================================================
# Section 4: Cloud IAM OAuth2, Cloud Run OIDC, and Secret Manager Resolution
# ============================================================================
def _get_gcp_oauth_access_token() -> str:
    """Return a cached Google Cloud OAuth 2.0 access token for `oracledatabase.googleapis.com`."""
    now = time.time()
    if _OAUTH_TOKEN_CACHE["token"] and now < _OAUTH_TOKEN_CACHE["expires_at"]:
        return _OAUTH_TOKEN_CACHE["token"]

    import google.auth
    from google.auth.transport.requests import Request

    creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
    creds.refresh(Request())
    _OAUTH_TOKEN_CACHE["token"] = creds.token
    _OAUTH_TOKEN_CACHE["expires_at"] = now + 300.0
    return creds.token


def _get_cloud_run_oidc_token(audience: str) -> str:
    """Return a cached OIDC ID token for invoking IAM-authenticated Cloud Run MCP services."""
    now = time.time()
    if (
        _OIDC_TOKEN_CACHE["token"]
        and _OIDC_TOKEN_CACHE.get("audience") == audience
        and now < _OIDC_TOKEN_CACHE["expires_at"]
    ):
        return _OIDC_TOKEN_CACHE["token"]

    import google.auth
    from google.auth.transport.requests import Request
    from google.oauth2 import id_token

    req = Request()
    token: Optional[str] = None
    try:
        creds, _ = google.auth.default()
        creds.refresh(req)
        token = getattr(creds, "id_token", None)
    except Exception:
        pass

    if not token:
        try:
            token = id_token.fetch_id_token(req, audience)
        except Exception:
            pass

    if not token:
        raise RuntimeError(f"Unable to obtain OIDC ID token for Cloud Run service {audience}")

    _OIDC_TOKEN_CACHE["token"] = token
    _OIDC_TOKEN_CACHE["audience"] = audience
    _OIDC_TOKEN_CACHE["expires_at"] = now + 300.0
    return token


def _resolve_secret_value(secret_name: str) -> str:
    """Resolve and cache a UTF-8 Google Cloud Secret Manager secret payload."""
    if not secret_name or "/000000000000/" in secret_name:
        return ""
    if secret_name in _SECRET_CACHE:
        return _SECRET_CACHE[secret_name]
    try:
        from google.cloud import secretmanager  # type: ignore

        client = secretmanager.SecretManagerServiceClient()
        response = client.access_secret_version(request={"name": secret_name})
        secret_payload = response.payload.data.decode("UTF-8").strip()
        if secret_payload:
            _SECRET_CACHE[secret_name] = secret_payload
            return secret_payload
    except Exception as exc:
        logger.debug("Secret Manager lookup skipped for %s: %s", secret_name, exc)
    return ""


def _resolve_ords_password(password: Optional[str] = None) -> str:
    """Resolve database password for ORDS Basic Authentication over TLS 1.3."""
    if password:
        return password
    env_pwd = os.environ.get("ORACLE_DB_PASSWORD") or os.environ.get("ORACLE_ADMIN_PASSWORD")
    if env_pwd:
        return env_pwd
    cfg = load_database_config()
    secret_name = (
        os.environ.get("ORACLE_GCP_SECRET_NAME")
        or cfg.get_active_connection().gcp_secret_name
        or ""
    )
    secret_payload = _resolve_secret_value(secret_name)
    if secret_payload:
        return secret_payload
    raise RuntimeError(
        "Unable to resolve Oracle password for ORDS HTTPS authentication. "
        "Set `ORACLE_DB_PASSWORD` or configure Google Cloud Secret Manager (`ORACLE_GCP_SECRET_NAME`)."
    )


def _resolve_java_toolkit_auth_token(auth_token: Optional[str] = None) -> str:
    """Resolve Bearer token for Oracle DB MCP Java Toolkit (`ORACLE_DB_TOOLKIT_AUTH_TOKEN`)."""
    if auth_token:
        return auth_token
    env_tok = os.environ.get("ORACLE_DB_TOOLKIT_AUTH_TOKEN")
    if env_tok:
        return env_tok.strip()
    secret_name = os.environ.get("ORACLE_JAVA_MCP_TOOLKIT_SECRET_NAME", "")
    secret_payload = _resolve_secret_value(secret_name)
    if secret_payload:
        return secret_payload
    raise RuntimeError(
        "Unable to resolve Bearer token for Oracle DB MCP Java Toolkit. "
        "Set `ORACLE_DB_TOOLKIT_AUTH_TOKEN` or configure `ORACLE_JAVA_MCP_TOOLKIT_SECRET_NAME`."
    )


# ============================================================================
# Section 5: Safe SQL Bind Parameter Interpolation & Result Value Coercion
# ============================================================================
def interpolate_sql_bind_params(
    sql: str,
    params: Optional[Dict[str, Any]] = None,
    max_rows: Optional[int] = None,
) -> str:
    """Safely format `:bind_param` placeholders for remote MCP endpoints that accept SQL strings.

    Hardening controls:
      - Sorts parameter keys longest-first so `:s_start` never collides with `:s`.
      - Uses a lambda replacement in `re.sub` so backslash sequences (e.g. `\\1`, `\\g<0>`)
        in user strings are never interpreted as regex backreferences.
      - Rejects non-finite floats (`NaN`, `Infinity`) and strips NUL (`\\x00`) bytes.
      - Escapes single quotes per SQL standard (`'` -> `''`).
      - Bounds `FETCH FIRST N ROWS ONLY` to `1..5000` rows.
    """
    cleaned = sql.strip().rstrip(";")
    if params:
        for key in sorted(params.keys(), key=len, reverse=True):
            val = params[key]
            if val is None:
                replacement = "NULL"
            elif isinstance(val, bool):
                replacement = "1" if val else "0"
            elif isinstance(val, int):
                replacement = str(val)
            elif isinstance(val, float):
                if not math.isfinite(val):
                    raise ValueError(f"Non-finite numeric bind parameter '{key}': {val!r}")
                replacement = repr(val)
            else:
                sanitized = str(val).replace("\x00", "")
                escaped = sanitized.replace("'", "''")
                replacement = f"'{escaped}'"
            cleaned = re.sub(
                rf":{re.escape(key)}\b",
                lambda _m, rep=replacement: rep,
                cleaned,
            )

    if (
        max_rows
        and max_rows > 0
        and cleaned.upper().startswith(("SELECT", "WITH"))
        and "FETCH FIRST" not in cleaned.upper()
        and "ROWNUM" not in cleaned.upper()
    ):
        bounded = min(max(1, int(max_rows)), 5000)
        cleaned = f"{cleaned} FETCH FIRST {bounded} ROWS ONLY"
    return cleaned


def _coerce_value(val: Any, col_type: str = "") -> Any:
    """Coerce string numbers from JSON/CSV MCP responses into native Python `int` or `float`."""
    if val is None or isinstance(val, (int, float, bool)):
        return val
    if not isinstance(val, str):
        return val
    s = val.strip()
    if s == "":
        return None
    upper_type = (col_type or "").upper()
    if upper_type in ("NUMBER", "FLOAT", "BINARY_FLOAT", "BINARY_DOUBLE", "INTEGER"):
        try:
            if "." in s:
                f = float(s)
                return int(f) if f.is_integer() and s.endswith(".0") else f
            return int(s)
        except ValueError:
            return val
    if re.fullmatch(r"-?\d+", s):
        # Preserve leading-zero identifiers such as ZIP codes or codes ('01')
        if len(s) > 1 and s.startswith("0") and not s.startswith("0."):
            return s
        try:
            return int(s)
        except ValueError:
            return s
    if re.fullmatch(r"-?\d+\.\d+", s):
        try:
            return float(s)
        except ValueError:
            return s
    return val


# ============================================================================
# Section 6: Backend 1 — Google Cloud Managed Oracle Database MCP
# ============================================================================
def execute_via_gcp_managed_oracle_mcp(
    schema: str,
    sql: str,
    params: Optional[Dict[str, Any]] = None,
    max_rows: int = 500,
    project_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Execute SQL via Google Cloud Managed Oracle Database MCP (`https://oracledatabase.googleapis.com/mcp`)."""
    norm_schema = validate_oracle_identifier(schema, "schema")
    conn_resource = _resolve_gcp_db_connection(norm_schema)
    if not conn_resource:
        raise ValueError(f"No Google Cloud DatabaseConnection configured for schema {norm_schema}")

    resolved_project = (
        project_id
        or os.environ.get("GOOGLE_CLOUD_PROJECT")
        or load_database_config().get_active_connection().project_id
    )
    effective_sql = interpolate_sql_bind_params(sql, params=params, max_rows=max_rows)
    token = _get_gcp_oauth_access_token()
    endpoint = _require_https_url(GCP_MANAGED_ORACLE_MCP_URL, "GCP Managed Oracle MCP URL")

    t0 = time.monotonic()
    resp = requests.post(
        endpoint,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "x-goog-user-project": resolved_project,
        },
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {
                "name": "database_connection_executesql",
                "arguments": {
                    "name": conn_resource,
                    "sqlStatement": effective_sql,
                },
            },
        },
        timeout=30,
    )
    elapsed_ms = round((time.monotonic() - t0) * 1000.0, 2)
    resp.raise_for_status()
    payload = resp.json()
    result = payload.get("result", {})
    if result.get("isError"):
        err_texts = [c.get("text", "") for c in result.get("content", []) if isinstance(c, dict)]
        raise RuntimeError("\n".join(err_texts) or f"MCP error from {endpoint}")

    structured = result.get("structuredContent") or {}
    if not structured and result.get("content"):
        raw_text = result["content"][0].get("text", "{}")
        structured = json.loads(raw_text)

    meta = structured.get("metadata") or {}
    if str(meta.get("status", "")).upper() == "ERROR" or meta.get("message"):
        raise RuntimeError(str(meta.get("message") or "DatabaseConnection ExecuteSql error").strip())

    sql_results = structured.get("sqlResults") or []
    columns: List[str] = []
    rows: List[Dict[str, Any]] = []
    if sql_results:
        first_res = sql_results[0]
        if "error" in first_res:
            raise RuntimeError(str(first_res["error"]))
        col_defs = first_res.get("columns") or []
        columns = [str(c.get("name", "")).upper() for c in col_defs if c.get("name")]
        col_types = [str(c.get("type", "")).upper() for c in col_defs]
        for r_obj in first_res.get("rows") or []:
            vals = r_obj.get("values") or []
            row_dict: Dict[str, Any] = {}
            for idx, col_name in enumerate(columns):
                v_entry = vals[idx] if idx < len(vals) else {}
                raw_val = None if v_entry.get("null") else v_entry.get("value")
                c_type = col_types[idx] if idx < len(col_types) else ""
                row_dict[col_name] = _coerce_value(raw_val, c_type)
            rows.append(row_dict)

    return {
        "columns": columns,
        "rows": rows[:max_rows],
        "mcp_backend": "gcp_managed_oracle_mcp",
        "mcp_backend_label": MCP_BACKEND_LABELS["gcp_managed_oracle_mcp"],
        "mcp_endpoint": endpoint,
        "mcp_resource": conn_resource,
        "latency_ms": elapsed_ms,
    }


# ============================================================================
# Section 7: Backend 2 — Google Cloud MCP Toolbox for Databases (Cloud Run)
# ============================================================================
def execute_via_mcp_toolbox_cloud_run(
    schema: str,
    sql: str,
    params: Optional[Dict[str, Any]] = None,
    max_rows: int = 500,
) -> Dict[str, Any]:
    """Execute SQL via Google Cloud MCP Toolbox for Databases deployed on Cloud Run."""
    norm_schema = validate_oracle_identifier(schema or "INDUSTRY_HEALTHCARE", "schema")
    tool_name = "retail_execute_sql" if norm_schema == "INDUSTRY_RETAIL" else "healthcare_execute_sql"
    effective_sql = interpolate_sql_bind_params(sql, params=params, max_rows=max_rows)
    base_url = _require_https_url(_resolve_toolbox_base_url(), "Cloud Run Toolbox base URL")
    token = _get_cloud_run_oidc_token(base_url)
    endpoint = f"{base_url}/mcp"

    t0 = time.monotonic()
    resp = requests.post(
        endpoint,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {
                "name": tool_name,
                "arguments": {"sql": effective_sql},
            },
        },
        timeout=30,
    )
    elapsed_ms = round((time.monotonic() - t0) * 1000.0, 2)
    resp.raise_for_status()
    payload = resp.json()
    if "error" in payload:
        raise RuntimeError(str(payload["error"]))
    result = payload.get("result", {})
    if result.get("isError"):
        err_texts = [c.get("text", "") for c in result.get("content", []) if isinstance(c, dict)]
        raise RuntimeError("\n".join(err_texts) or "MCP Toolbox execution error")

    content_items = result.get("content") or []
    rows: List[Dict[str, Any]] = []
    columns: List[str] = []
    for item in content_items:
        txt = (item.get("text") or "").strip()
        if not txt or txt == "null":
            continue
        parsed = json.loads(txt)
        if isinstance(parsed, list):
            for elem in parsed:
                if isinstance(elem, dict):
                    norm_row = {str(k).upper(): _coerce_value(v) for k, v in elem.items()}
                    if not columns:
                        columns = list(norm_row.keys())
                    rows.append(norm_row)
        elif isinstance(parsed, dict):
            norm_row = {str(k).upper(): _coerce_value(v) for k, v in parsed.items()}
            if not columns:
                columns = list(norm_row.keys())
            rows.append(norm_row)

    return {
        "columns": columns,
        "rows": rows[:max_rows],
        "mcp_backend": "mcp_toolbox_cloud_run",
        "mcp_backend_label": MCP_BACKEND_LABELS["mcp_toolbox_cloud_run"],
        "mcp_endpoint": endpoint,
        "mcp_tool": tool_name,
        "latency_ms": elapsed_ms,
    }


# ============================================================================
# Section 8: Backend 3 — Official Oracle SQLcl MCP Server (Optional Demo Mode)
# ============================================================================
def execute_via_oracle_sqlcl_mcp(
    schema: str,
    sql: str,
    params: Optional[Dict[str, Any]] = None,
    max_rows: int = 500,
) -> Dict[str, Any]:
    """Execute SQL via Official Oracle SQLcl MCP Server (`sql -mcp`) behind Cloud Run VPC egress."""
    norm_schema = validate_oracle_identifier(schema, "schema")
    conn_name = _resolve_sqlcl_connection(norm_schema)
    effective_sql = interpolate_sql_bind_params(sql, params=params, max_rows=max_rows)
    base_url = _require_https_url(_resolve_toolbox_base_url(), "Cloud Run SQLcl gateway URL")
    token = _get_cloud_run_oidc_token(base_url)
    endpoint = f"{base_url}/sqlcl/mcp"

    t0 = time.monotonic()
    resp = requests.post(
        endpoint,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {
                "name": "run-sql",
                "arguments": {
                    "schema": norm_schema,
                    "connection_name": conn_name,
                    "sql": effective_sql,
                    "model": "gemini-2.5-pro",
                    "mcp_client": "oracle-gemini-multi-agent-mcp",
                },
            },
        },
        timeout=45,
    )
    elapsed_ms = round((time.monotonic() - t0) * 1000.0, 2)
    resp.raise_for_status()
    payload = resp.json()
    result = payload.get("result", {})
    structured = result.get("structuredContent") or {}
    if result.get("isError") or structured.get("status") == "ERROR":
        err_msg = structured.get("error") or "\n".join(
            c.get("text", "") for c in result.get("content", []) if isinstance(c, dict)
        )
        raise RuntimeError(err_msg or "Oracle SQLcl MCP execution error")

    columns = [str(c).upper() for c in (structured.get("columns") or [])]
    raw_struct_rows = structured.get("rows") or []
    rows = []
    for r in raw_struct_rows:
        first_val = str(next(iter(r.values()), "") or "").strip()
        if re.fullmatch(
            r"\d+\s+rows?\s+selected\.?|no\s+rows\s+selected\.?",
            first_val,
            flags=re.IGNORECASE,
        ):
            continue
        rows.append({str(k).upper(): _coerce_value(v) for k, v in r.items()})

    if not columns and result.get("content"):
        csv_text = "\n".join(
            c.get("text", "") for c in result.get("content", []) if isinstance(c, dict)
        ).strip()
        if csv_text and not csv_text.startswith("Error") and "ORA-" not in csv_text:
            reader = csv.reader(io.StringIO(csv_text))
            all_rows = [
                r for r in reader
                if any(cell.strip() for cell in r)
                and not re.fullmatch(
                    r"\d+\s+rows?\s+selected\.?|no\s+rows\s+selected\.?",
                    r[0].strip(),
                    flags=re.IGNORECASE,
                )
            ]
            if all_rows:
                columns = [c.strip().upper() for c in all_rows[0]]
                for raw in all_rows[1:]:
                    if [c.strip().upper() for c in raw] == columns:
                        continue
                    rows.append(
                        {
                            columns[i]: _coerce_value(raw[i] if i < len(raw) else "")
                            for i in range(len(columns))
                        }
                    )

    return {
        "columns": columns,
        "rows": rows[:max_rows],
        "mcp_backend": "oracle_sqlcl_mcp",
        "mcp_backend_label": MCP_BACKEND_LABELS["oracle_sqlcl_mcp"],
        "mcp_endpoint": endpoint,
        "sqlcl_connection_name": conn_name,
        "latency_ms": elapsed_ms,
    }


# ============================================================================
# Section 9: Backend 4 — Official Oracle DB MCP Java Toolkit (Streamable HTTP)
# ============================================================================
def _normalize_sql_for_java_toolkit_read_query(sql: str) -> str:
    """Normalize SQL so upstream `Utils.looksSelect(sql)` accepts SELECTs, comments, and WITH CTEs."""
    cleaned = sql.strip().rstrip(";").strip()
    # Strip leading single-line `--` and non-hint `/* ... */` comments so index 0 starts cleanly
    while True:
        if cleaned.startswith("--"):
            nl = cleaned.find("\n")
            cleaned = "" if nl == -1 else cleaned[nl + 1 :].lstrip()
        elif cleaned.startswith("/*") and not cleaned.startswith("/*+"):
            end = cleaned.find("*/")
            if end == -1:
                break
            cleaned = cleaned[end + 2 :].lstrip()
        else:
            break

    if cleaned and not re.match(r"^SELECT\b", cleaned, flags=re.IGNORECASE):
        if re.match(r"^(WITH\b|\()", cleaned, flags=re.IGNORECASE):
            cleaned = f"SELECT * FROM (\n{cleaned}\n)"
    return cleaned


def _parse_mcp_streamable_http_response(resp: requests.Response) -> Dict[str, Any]:
    """Parse an MCP Streamable HTTP response supporting both `application/json` and SSE `text/event-stream`."""
    content_type = (resp.headers.get("Content-Type") or "").lower()
    raw_text = resp.text or ""
    if (
        "text/event-stream" in content_type
        or raw_text.lstrip().startswith("data:")
        or raw_text.lstrip().startswith("event:")
    ):
        last_msg: Optional[Dict[str, Any]] = None
        data_lines: List[str] = []
        for line in raw_text.splitlines():
            stripped = line.rstrip("\r")
            if stripped.startswith("data:"):
                data_lines.append(stripped[5:].lstrip())
            elif stripped == "" and data_lines:
                candidate = "\n".join(data_lines).strip()
                data_lines = []
                if candidate and candidate != "[DONE]":
                    parsed = json.loads(candidate)
                    if isinstance(parsed, dict) and ("result" in parsed or "error" in parsed):
                        last_msg = parsed
        if data_lines:
            candidate = "\n".join(data_lines).strip()
            if candidate and candidate != "[DONE]":
                parsed = json.loads(candidate)
                if isinstance(parsed, dict) and ("result" in parsed or "error" in parsed):
                    last_msg = parsed
        if last_msg is not None:
            return last_msg
        raise RuntimeError(f"Empty SSE response from Oracle DB MCP Java Toolkit: {raw_text[:200]}")

    payload = resp.json()
    if not isinstance(payload, dict):
        raise RuntimeError("Unexpected non-object JSON-RPC response from Oracle DB MCP Java Toolkit")
    return payload


def _build_java_toolkit_headers(endpoint: str, auth_token: Optional[str] = None) -> Dict[str, str]:
    """Build headers supporting Cloud Run IAM OIDC + toolkit Bearer auth without header collision."""
    toolkit_token = _resolve_java_toolkit_auth_token(auth_token)
    headers: Dict[str, str] = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
    }
    parsed = urlparse(endpoint)
    cloud_run_host = urlparse(_resolve_toolbox_base_url()).netloc
    if parsed.netloc == cloud_run_host or parsed.netloc.endswith(".run.app"):
        audience = f"{parsed.scheme}://{parsed.netloc}"
        oidc_token = _get_cloud_run_oidc_token(audience)
        headers["Authorization"] = f"Bearer {oidc_token}"
        headers["X-Toolkit-Authorization"] = f"Bearer {toolkit_token}"
    else:
        headers["Authorization"] = f"Bearer {toolkit_token}"
    return headers


def _init_java_toolkit_session(endpoint: str, base_headers: Dict[str, str]) -> str:
    """Perform stateful MCP Streamable HTTP `initialize` + `notifications/initialized` handshake."""
    init_resp = requests.post(
        endpoint,
        headers=base_headers,
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2025-03-26",
                "capabilities": {},
                "clientInfo": {"name": "oracle-gemini-multi-agent-mcp", "version": "2.0.0"},
            },
        },
        timeout=20,
    )
    init_resp.raise_for_status()
    session_id = ""
    for hk, hv in init_resp.headers.items():
        if hk.lower() == "mcp-session-id" and hv:
            session_id = hv.strip()
            break
    if not session_id:
        raise RuntimeError(
            "Oracle DB MCP Java Toolkit did not return an `Mcp-Session-Id` header on initialize"
        )

    _parse_mcp_streamable_http_response(init_resp)
    notif_headers = dict(base_headers)
    notif_headers["Mcp-Session-Id"] = session_id
    notif_resp = requests.post(
        endpoint,
        headers=notif_headers,
        json={"jsonrpc": "2.0", "method": "notifications/initialized"},
        timeout=15,
    )
    if notif_resp.status_code >= 400:
        notif_resp.raise_for_status()
    return session_id


def execute_via_oracle_db_mcp_java_toolkit(
    schema: str,
    sql: str,
    params: Optional[Dict[str, Any]] = None,
    max_rows: int = 500,
    auth_token: Optional[str] = None,
) -> Dict[str, Any]:
    """Execute read-only SQL via Oracle's Java MCP Toolkit (`oracle-db-mcp-java-toolkit` `read-query`)."""
    norm_schema = validate_oracle_identifier(schema or "INDUSTRY_HEALTHCARE", "schema")
    if norm_schema != "INDUSTRY_HEALTHCARE":
        raise ValueError(
            f"Oracle DB MCP Java Toolkit is currently bound to INDUSTRY_HEALTHCARE, not '{norm_schema}'"
        )

    effective_sql = interpolate_sql_bind_params(sql, params=params, max_rows=max_rows)
    normalized_sql = _normalize_sql_for_java_toolkit_read_query(effective_sql)
    endpoint = _require_https_url(
        os.environ.get("ORACLE_JAVA_MCP_TOOLKIT_URL") or f"{_resolve_toolbox_base_url()}/java-mcp/mcp",
        "Oracle DB MCP Java Toolkit URL",
    )
    base_headers = _build_java_toolkit_headers(endpoint, auth_token=auth_token)

    def _call_read_query(session_id: str) -> requests.Response:
        call_headers = dict(base_headers)
        call_headers["Mcp-Session-Id"] = session_id
        return requests.post(
            endpoint,
            headers=call_headers,
            json={
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/call",
                "params": {
                    "name": "read-query",
                    "arguments": {"sql": normalized_sql},
                },
            },
            timeout=30,
        )

    t0 = time.monotonic()
    with _JAVA_TOOLKIT_SESSION_LOCK:
        session_id = _JAVA_TOOLKIT_SESSIONS.get(endpoint)
        if not session_id:
            session_id = _init_java_toolkit_session(endpoint, base_headers)
            _JAVA_TOOLKIT_SESSIONS[endpoint] = session_id

    resp = _call_read_query(session_id)
    if resp.status_code in (400, 404):
        # Cached session may have expired on container recycle/scale-to-zero; re-initialize once.
        with _JAVA_TOOLKIT_SESSION_LOCK:
            if _JAVA_TOOLKIT_SESSIONS.get(endpoint) == session_id:
                _JAVA_TOOLKIT_SESSIONS.pop(endpoint, None)
            session_id = _init_java_toolkit_session(endpoint, base_headers)
            _JAVA_TOOLKIT_SESSIONS[endpoint] = session_id
        resp = _call_read_query(session_id)

    elapsed_ms = round((time.monotonic() - t0) * 1000.0, 2)
    resp.raise_for_status()
    payload = _parse_mcp_streamable_http_response(resp)
    if "error" in payload:
        raise RuntimeError(str(payload["error"]))

    result = payload.get("result", {})
    if result.get("isError"):
        err_texts = [c.get("text", "") for c in result.get("content", []) if isinstance(c, dict)]
        raise RuntimeError("\n".join(err_texts) or "Oracle DB MCP Java Toolkit execution error")

    raw_rows: Optional[List[Dict[str, Any]]] = None
    structured = result.get("structuredContent") or {}
    if isinstance(structured, dict) and isinstance(structured.get("rows"), list):
        raw_rows = structured["rows"]
    elif result.get("content"):
        for item in result.get("content") or []:
            txt = (item.get("text") or "").strip() if isinstance(item, dict) else ""
            if txt:
                parsed_txt = json.loads(txt)
                if isinstance(parsed_txt, list):
                    raw_rows = parsed_txt
                    break
                if isinstance(parsed_txt, dict) and isinstance(parsed_txt.get("rows"), list):
                    raw_rows = parsed_txt["rows"]
                    break

    columns: List[str] = []
    rows: List[Dict[str, Any]] = []
    for elem in raw_rows or []:
        if not isinstance(elem, dict):
            continue
        norm_row = {str(k).upper(): _coerce_value(v) for k, v in elem.items()}
        if not columns:
            columns = list(norm_row.keys())
        rows.append(norm_row)

    return {
        "columns": columns,
        "rows": rows[:max_rows],
        "mcp_backend": "oracle_db_mcp_java_toolkit",
        "mcp_backend_label": MCP_BACKEND_LABELS["oracle_db_mcp_java_toolkit"],
        "mcp_endpoint": endpoint,
        "mcp_tool": "read-query",
        "latency_ms": elapsed_ms,
    }


# ============================================================================
# Section 10: Backend 5 — Oracle ORDS HTTPS REST-Enabled SQL MCP
# ============================================================================
def execute_via_oracle_ords_mcp(
    schema: str,
    sql: str,
    params: Optional[Dict[str, Any]] = None,
    max_rows: int = 500,
    password: Optional[str] = None,
) -> Dict[str, Any]:
    """Execute SQL via Oracle REST Data Services (ORDS) REST-Enabled SQL over HTTPS (`/_/sql`).

    Provides 100% L7 HTTPS (TLS 1.3) transport inspectable by Web Application Firewalls
    (Google Cloud Armor / Apigee) with ZERO SQL*Net (`1521`) port exposure.
    """
    norm_schema = validate_oracle_identifier(schema or "INDUSTRY_BANKING", "schema")
    raw_endpoint = _resolve_ords_endpoint(norm_schema)
    if not raw_endpoint:
        raise ValueError(f"No ORDS HTTPS endpoint configured for schema '{norm_schema}'")
    endpoint = _require_https_url(raw_endpoint, f"ORDS endpoint for {norm_schema}")

    db_user = SCHEMA_TO_DB_USER.get(norm_schema, f"{norm_schema}_APP")
    resolved_pwd = _resolve_ords_password(password)
    basic_b64 = base64.b64encode(f"{db_user}:{resolved_pwd}".encode("utf-8")).decode("ascii")

    effective_sql = interpolate_sql_bind_params(sql, params=params, max_rows=max_rows)
    # `norm_schema` is strictly validated above against ^[A-Z][A-Z0-9_$#]{0,127}$
    script_payload = f"ALTER SESSION SET CURRENT_SCHEMA = {norm_schema};\n{effective_sql};"
    headers: Dict[str, str] = {
        "Content-Type": "application/sql",
        "Accept": "application/json",
    }

    toolbox_base = _resolve_toolbox_base_url()
    parsed_ep = urlparse(endpoint)
    if endpoint.startswith(toolbox_base) or parsed_ep.netloc.endswith(".run.app"):
        # Authenticated Cloud Run HTTPS edge -> private VPC ORDS endpoint
        audience = f"{parsed_ep.scheme}://{parsed_ep.netloc}"
        oidc_token = _get_cloud_run_oidc_token(audience)
        headers["Authorization"] = f"Bearer {oidc_token}"
        headers["X-ORDS-Authorization"] = f"Basic {basic_b64}"
    else:
        # Direct HTTPS (TLS 1.3) to Autonomous AI Database managed ORDS gateway
        headers["Authorization"] = f"Basic {basic_b64}"

    t0 = time.monotonic()
    resp = requests.post(
        endpoint,
        data=script_payload.encode("utf-8"),
        headers=headers,
        timeout=30,
    )
    elapsed_ms = round((time.monotonic() - t0) * 1000.0, 2)
    resp.raise_for_status()
    payload = resp.json()

    items = payload.get("items") or []
    if not items:
        return {
            "columns": [],
            "rows": [],
            "mcp_backend": "oracle_ords_mcp",
            "mcp_backend_label": MCP_BACKEND_LABELS["oracle_ords_mcp"],
            "mcp_endpoint": endpoint,
            "ords_user": db_user,
            "latency_ms": elapsed_ms,
        }

    first_stmt = items[0]
    for stmt_item in items:
        if stmt_item.get("errorDetails") or stmt_item.get("errorCode"):
            err_detail = (
                stmt_item.get("errorDetails")
                or f"ORA-{stmt_item.get('errorCode')}: ORDS SQL execution error"
            )
            raise RuntimeError(str(err_detail).strip())
        if stmt_item.get("resultSet"):
            first_stmt = stmt_item

    rset = first_stmt.get("resultSet") or {}
    meta_list = rset.get("metadata") or []
    columns: List[str] = []
    col_json_map: List[Tuple[str, str, str]] = []
    for m in meta_list:
        col_upper = str(m.get("columnName") or m.get("jsonColumnName") or "").upper()
        json_col = str(m.get("jsonColumnName") or col_upper.lower())
        col_type = str(m.get("columnTypeName") or "").upper()
        if col_upper:
            columns.append(col_upper)
            col_json_map.append((col_upper, json_col, col_type))

    rows: List[Dict[str, Any]] = []
    for raw_item in rset.get("items") or []:
        if not isinstance(raw_item, dict):
            continue
        if col_json_map:
            row_dict: Dict[str, Any] = {}
            for col_upper, json_col, col_type in col_json_map:
                val = raw_item.get(json_col, raw_item.get(col_upper))
                row_dict[col_upper] = _coerce_value(val, col_type)
            rows.append(row_dict)
        else:
            norm_row = {str(k).upper(): _coerce_value(v) for k, v in raw_item.items()}
            if not columns:
                columns = list(norm_row.keys())
            rows.append(norm_row)

    return {
        "columns": columns,
        "rows": rows[:max_rows],
        "mcp_backend": "oracle_ords_mcp",
        "mcp_backend_label": MCP_BACKEND_LABELS["oracle_ords_mcp"],
        "mcp_endpoint": endpoint,
        "ords_user": db_user,
        "latency_ms": elapsed_ms,
    }
