"""Client for Google Cloud Managed Oracle Database MCP Server & ExecuteSql Data API.

Connects to Google Cloud's managed Oracle Database@Google Cloud MCP endpoint
(`https://oracledatabase.googleapis.com/mcp`) using Application Default Credentials
(ADC) and JSON-RPC 2.0 `database_connection_executesql` tool calls, and exposes
universal MCP configuration descriptors for ADK 2.0 and external MCP clients.
"""

from __future__ import annotations

import json
import logging
import os
import subprocess
from typing import Any, Dict, Optional
from urllib.parse import urlparse
import urllib.request

from config.config_loader import load_database_config

logger = logging.getLogger(__name__)


# ============================================================================
# Section 1: Endpoint Validation & Google Cloud Managed Oracle MCP Client
# ============================================================================
def _validate_https_endpoint(url: str) -> str:
    """Ensure remote MCP endpoints strictly use HTTPS to prevent SSRF or cleartext leaks."""
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.netloc:
        raise ValueError(f"MCP endpoint must be a valid HTTPS URL, got: {url!r}")
    return url


class GcpOracleExecuteSqlMcpClient:
    """Calls Google Cloud's Oracle Database@Google Cloud MCP Server (`database_connection_executesql`)."""

    def __init__(
        self,
        project_id: Optional[str] = None,
        location: Optional[str] = None,
    ) -> None:
        db_cfg = load_database_config()
        active_conn = db_cfg.get_active_connection()
        self.project_id = project_id or os.environ.get("GOOGLE_CLOUD_PROJECT") or active_conn.project_id
        self.location = location or os.environ.get("GOOGLE_CLOUD_LOCATION") or active_conn.region

        mcp_meta = db_cfg.mcp_backends.get("gcp_managed_oracle_mcp", {})
        raw_endpoint = mcp_meta.get(
            "prod_endpoint",
            "https://oracledatabase.googleapis.com/mcp",
        )
        self.mcp_endpoint = _validate_https_endpoint(raw_endpoint)

    # ------------------------------------------------------------------------
    # Section 2: Google Cloud OAuth 2.0 Bearer Token Resolution
    # ------------------------------------------------------------------------
    @staticmethod
    def _get_gcloud_bearer_token() -> str:
        """Obtain a Google Cloud OAuth 2.0 access token via ADC or `gcloud auth print-access-token`."""
        try:
            import google.auth  # type: ignore
            import google.auth.transport.requests  # type: ignore

            creds, _ = google.auth.default(
                scopes=["https://www.googleapis.com/auth/cloud-platform"]
            )
            creds.refresh(google.auth.transport.requests.Request())
            if creds.token:
                return creds.token
        except Exception:
            pass

        result = subprocess.run(
            ["gcloud", "auth", "print-access-token"],
            capture_output=True,
            text=True,
            check=True,
            timeout=15,
        )
        return result.stdout.strip()

    # ------------------------------------------------------------------------
    # Section 3: JSON-RPC 2.0 `database_connection_executesql` Invocation
    # ------------------------------------------------------------------------
    def call_database_connection_executesql(
        self,
        sql_statement: str,
        database_id: Optional[str] = None,
        secret_version: Optional[str] = None,
        resource_type: str = "autonomousDatabases",
    ) -> Dict[str, Any]:
        """Invoke `database_connection_executesql` on Google Cloud's Managed OracleDB MCP server."""
        db_cfg = load_database_config()
        active_conn = db_cfg.get_active_connection()
        resolved_db_id = database_id or active_conn.adb_instance_id or "your-adb-26ai-instance"
        resolved_secret = (
            secret_version
            or active_conn.gcp_secret_name
            or os.environ.get("ORACLE_GCP_SECRET_NAME", "")
        )
        if not resolved_secret:
            raise ValueError(
                "A Google Cloud Secret Manager resource path (`secret_version`) is required."
            )

        token = self._get_gcloud_bearer_token()
        connection_parent = f"projects/{self.project_id}/locations/{self.location}"
        db_resource = (
            f"projects/{self.project_id}/locations/{self.location}/"
            f"{resource_type}/{resolved_db_id}"
        )

        rpc_payload = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {
                "name": "database_connection_executesql",
                "arguments": {
                    "name": connection_parent,
                    "sqlStatement": sql_statement,
                    "databaseConnection": {
                        "database": db_resource,
                        "credential": {
                            "usernamePassword": {
                                "secretVersion": resolved_secret,
                            }
                        },
                    },
                },
            },
        }

        req = urllib.request.Request(
            self.mcp_endpoint,
            data=json.dumps(rpc_payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
                "X-Goog-User-Project": self.project_id,
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))

    # ------------------------------------------------------------------------
    # Section 4: Universal MCP Client Configuration Descriptors
    # ------------------------------------------------------------------------
    @staticmethod
    def get_adk_and_mcp_descriptor(
        project_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Return portable MCP server configuration snippets across all supported Oracle MCP mechanisms."""
        resolved_project = project_id or os.environ.get("GOOGLE_CLOUD_PROJECT", "your-gcp-project-id")
        return {
            "custom_fastmcp_stdio": {
                "command": "python3",
                "args": ["-m", "mcp_server.oracle_mcp_server"],
                "description": (
                    "Universal Python FastMCP + python-oracledb Thin Mode server "
                    "(Read + Governed DML CRUD across Autonomous DB, Exadata, BaseDB, and GCE)"
                ),
            },
            "gcp_managed_oracledatabase_mcp": {
                "url": "https://oracledatabase.googleapis.com/mcp",
                "tool": "database_connection_executesql",
                "headers": {"X-Goog-User-Project": resolved_project},
                "description": "Google Cloud Managed Oracle Database@Google Cloud MCP Server (PSC-I)",
            },
            "oracle_ords_https_mcp": {
                "protocol": "ORDS REST-Enabled SQL (POST /ords/<schema>/_/sql)",
                "transport": "https",
                "description": "L7 Cloud Armor WAF-inspectable HTTPS transport with zero SQL*Net exposure",
            },
            "mcp_toolbox_cloud_run": {
                "transport": "streamable_http_https_tls",
                "description": "Google Cloud MCP Toolbox for Databases on Cloud Run with Direct VPC Egress",
            },
            "oracle_db_mcp_java_toolkit": {
                "transport": "streamable_http_https_tls",
                "enabled_tools": ["read-query", "db-ping", "explain-plan"],
                "description": "Official Oracle DB MCP Java Toolkit (HTTPS TLS + Bearer Auth + Read-Only Allowlist)",
            },
            "oracle_official_sqlcl_mcp": {
                "command": "sql",
                "args": ["-mcp"],
                "reference_url": "https://www.oracle.com/mcp/",
                "description": "Official Oracle SQLcl MCP server for saved TNS/Cloud Wallet connections (optional demo mode)",
            },
        }

    # Backwards-compatible alias retained for existing callers/tests
    get_jetski_and_adk_mcp_descriptor = get_adk_and_mcp_descriptor
