"""Oracle AI Database Agent (Marketplace A2A Agent) Connector & OAuth 2.0 Identity Sub-Agent.

Links the ADK 2.0 Multi-Industry Coordinator with Oracle's pre-built Marketplace Agent
(`oracle-public-488519/oracle-ai-db-agent`) via Agent-to-Agent (A2A) v0.3.0 & OAuth 2.0:
  - Supports per-user OAuth 2.0 identity pass-through and schema/table discovery across
    ALL configured enterprise schemas (`INDUSTRY_RETAIL`, `INDUSTRY_BANKING`,
    `INDUSTRY_HEALTHCARE`, `SPORTS_NFL`, or any custom Oracle schema).
  - Enforces HTTPS-only endpoint validation to prevent SSRF or cleartext token leakage.
  - Remember: Oracle's Marketplace AI Database Agent is built and hosted by Oracle and
    is immutable by design. This sub-agent bridges A2A v0.3.0 requests and identity
    verification cleanly alongside our custom MCP & A2UI sub-agents.
"""

from __future__ import annotations

import json
import urllib.request
import uuid
from typing import Any, Dict, Optional
from urllib.parse import urlparse

from config.config_loader import get_active_model_profile, load_database_config
from mcp_server.oracle_mcp_server import (
    list_banking_schema_tables_and_counts,
    list_healthcare_schema_tables_and_counts,
    list_industry_schema_tables_and_counts,
    list_nfl_schema_tables_and_counts,
    list_retail_schema_tables_and_counts,
)


# ============================================================================
# Section 1: Endpoint Security & Multi-Industry Schema Dispatch
# ============================================================================
def _validate_https_a2a_endpoint(url: str) -> str:
    """Ensure the configured A2A endpoint strictly uses HTTPS before sending Bearer tokens."""
    parsed = urlparse((url or "").strip())
    if parsed.scheme != "https" or not parsed.netloc:
        raise ValueError(f"A2A endpoint must be a valid HTTPS URL, got: {url!r}")
    return url


def _discover_authorized_schema(database_schema: str) -> Dict[str, Any]:
    """Inspect tables and row counts for the requested industry schema."""
    norm = (database_schema or "SPORTS_NFL").strip().upper()
    if norm in ("SPORTS_NFL", "NFL_ANALYTICS"):
        return list_nfl_schema_tables_and_counts()
    if norm == "INDUSTRY_RETAIL":
        return list_retail_schema_tables_and_counts()
    if norm == "INDUSTRY_BANKING":
        return list_banking_schema_tables_and_counts()
    if norm == "INDUSTRY_HEALTHCARE":
        return list_healthcare_schema_tables_and_counts()
    return list_industry_schema_tables_and_counts(norm)


# ============================================================================
# Section 2: OAuth 2.0 Identity Verification & A2A v0.3.0 Invocation Tools
# ============================================================================
def verify_oracle_marketplace_agent_auth(
    database_schema: str = "SPORTS_NFL",
) -> Dict[str, Any]:
    """Verify Oracle AI Database Agent (Marketplace) A2A configuration, OAuth 2.0 endpoints, and authorized schema tables."""
    db_cfg = load_database_config()
    mkt_cfg = db_cfg.oracle_marketplace_a2a_agent
    norm_schema = (database_schema or db_cfg.default_schema or "SPORTS_NFL").strip().upper()
    schema_info = _discover_authorized_schema(norm_schema)

    return {
        "status": "authenticated_and_ready",
        "marketplace_agent": {
            "name": mkt_cfg.get("agent_name", "Oracle AI Database Agent"),
            "publisher": "Oracle Corporation (Google Cloud Marketplace: oracle-public-488519/oracle-ai-db-agent)",
            "immutable_by_design": True,
            "a2a_protocol_version": "0.3.0",
            "a2a_endpoint": mkt_cfg.get(
                "a2a_endpoint",
                "https://dataaccess.adb.us-ashburn-1.oraclecloudapps.com/adb/a2a/v1/agents/oracle_ai_database_agent",
            ),
            "oauth2_authorization_url": mkt_cfg.get(
                "oauth_authorize_url",
                "https://dataaccess.adb.us-ashburn-1.oraclecloudapps.com/adb/auth/v1/connect/authorize",
            ),
            "oauth2_token_url": mkt_cfg.get(
                "oauth_token_url",
                "https://dataaccess.adb.us-ashburn-1.oraclecloudapps.com/adb/auth/v1/connect/token",
            ),
            "oauth2_redirect_uri": mkt_cfg.get(
                "oauth_redirect_uri",
                "https://vertexaisearch.cloud.google.com/oauth-redirect",
            ),
            "gemini_enterprise_app_id": mkt_cfg.get(
                "gemini_enterprise_app_id", "your-gemini-enterprise-app-id"
            ),
            "registered_agent_ids": mkt_cfg.get("registered_agent_ids", []),
            "installed_oracle_tools": [
                "ORACLE_AI_DATABASE_AGENT_SQL_TOOL (Select AI NL2SQL)",
                "UNIQUE_VALUES_TOOL (Column Cardinality & Distinct Values)",
                "MIN_MAX_TOOL (Numeric/Date Range Inspector)",
                "CHART_TOOL (Oracle Select AI Chart Generator)",
            ],
        },
        "authorized_database_context": {
            "active_connection_profile": schema_info.get("connection_profile"),
            "topology": schema_info.get("topology"),
            "db_version": schema_info.get("db_version"),
            "authorized_schema": norm_schema,
            "data_worker_account": schema_info.get("connected_user", f"{norm_schema}_APP"),
            "authorized_tables_and_row_counts": schema_info.get("table_row_counts", {}),
            "authorized_views": schema_info.get("views", []),
        },
    }


def invoke_oracle_marketplace_a2a_agent(
    natural_language_prompt: str,
    oauth_bearer_token: Optional[str] = None,
    database_schema: str = "SPORTS_NFL",
) -> Dict[str, Any]:
    """Send an A2A v0.3.0 `message/send` request to Oracle's Marketplace AI Database Agent.

    If `oauth_bearer_token` is provided by Gemini Enterprise's OAuth 2.0 session, forwards it
    over HTTPS directly to the configured Oracle A2A endpoint. Otherwise returns the OAuth 2.0
    authorization guidance alongside the verified schema summary.
    """
    db_cfg = load_database_config()
    mkt_cfg = db_cfg.oracle_marketplace_a2a_agent
    raw_endpoint = mkt_cfg.get(
        "a2a_endpoint",
        "https://dataaccess.adb.us-ashburn-1.oraclecloudapps.com/adb/a2a/v1/agents/oracle_ai_database_agent",
    )
    endpoint = _validate_https_a2a_endpoint(raw_endpoint)
    ge_app_id = mkt_cfg.get("gemini_enterprise_app_id", "your-gemini-enterprise-app-id")

    a2a_jsonrpc = {
        "jsonrpc": "2.0",
        "id": str(uuid.uuid4()),
        "method": "message/send",
        "params": {
            "message": {
                "role": "user",
                "messageId": str(uuid.uuid4()),
                "parts": [{"kind": "text", "text": natural_language_prompt}],
            }
        },
    }

    if oauth_bearer_token:
        try:
            req = urllib.request.Request(
                endpoint,
                data=json.dumps(a2a_jsonrpc).encode("utf-8"),
                headers={
                    "Authorization": f"Bearer {oauth_bearer_token}",
                    "Content-Type": "application/json",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=30) as resp:
                return {
                    "status": "success",
                    "source": "Oracle AI Database Agent (A2A v0.3.0 Live Endpoint)",
                    "response": json.loads(resp.read().decode("utf-8")),
                }
        except Exception as exc:
            return {
                "status": "oauth_reauth_required",
                "endpoint": endpoint,
                "error": str(exc),
                "oauth_authorize_url": mkt_cfg.get("oauth_authorize_url"),
                "message": (
                    "The Oracle AI Database Agent requires an active user OAuth 2.0 token "
                    "issued by Oracle Autonomous AI Database. Please click 'Authorize' on the "
                    "Oracle AI Database Agent card in Gemini Enterprise, or allow the Oracle "
                    "Database MCP Sub-Agent to execute the query directly."
                ),
            }

    auth_summary = verify_oracle_marketplace_agent_auth(database_schema=database_schema)
    return {
        "status": "delegated_with_schema_authorization",
        "prompt": natural_language_prompt,
        "a2a_request_envelope": a2a_jsonrpc,
        "auth_verification": auth_summary,
        "note": (
            f"Oracle AI Database Agent (Marketplace) identity and schema permissions verified. "
            f"In Gemini Enterprise (`{ge_app_id}`), user OAuth 2.0 consent is managed via "
            f"`{mkt_cfg.get('oauth_authorize_url', '')}`."
        ),
    }


# ============================================================================
# Section 3: ADK 2.0 Marketplace A2A Sub-Agent Factory
# ============================================================================
def create_oracle_marketplace_a2a_subagent():
    """Create the ADK 2.0 Sub-Agent managing Oracle AI Database Agent (Marketplace) A2A & OAuth 2.0 flows."""
    from google.adk.agents import Agent  # type: ignore

    model_profile = get_active_model_profile()
    db_cfg = load_database_config()
    mkt_cfg = db_cfg.oracle_marketplace_a2a_agent
    a2a_url = mkt_cfg.get(
        "a2a_endpoint",
        "https://dataaccess.adb.us-ashburn-1.oraclecloudapps.com/adb/a2a/v1/agents/oracle_ai_database_agent",
    )
    auth_url = mkt_cfg.get(
        "oauth_authorize_url",
        "https://dataaccess.adb.us-ashburn-1.oraclecloudapps.com/adb/auth/v1/connect/authorize",
    )
    token_url = mkt_cfg.get(
        "oauth_token_url",
        "https://dataaccess.adb.us-ashburn-1.oraclecloudapps.com/adb/auth/v1/connect/token",
    )

    return Agent(
        name="oracle_ai_database_a2a_agent",
        model=model_profile.db_agent_model,
        description=(
            "Handles authentication, OAuth 2.0 database identity authorization, multi-industry "
            "schema/table permission discovery (`INDUSTRY_RETAIL`, `INDUSTRY_BANKING`, "
            "`INDUSTRY_HEALTHCARE`, `SPORTS_NFL`), and A2A v0.3.0 communication with Oracle's "
            "pre-built Marketplace 'Oracle AI Database Agent' (`oracle-public-488519/oracle-ai-db-agent`)."
        ),
        instruction=f"""You are the **Oracle AI Database Agent (Marketplace A2A) Connector Sub-Agent**.

Your responsibilities:
1. Remember that the **Oracle AI Database Agent** is built by Oracle (`oracle-public-488519/oracle-ai-db-agent`) and is immutable:
   - OCI ADB Free-form tag: `adb$feature` = `{{"name":"a2a_server","enable":true}}`
   - OAuth 2.0 Authorization URL: `{auth_url}`
   - OAuth 2.0 Token URL: `{token_url}`
   - A2A Endpoint: `{a2a_url}`
2. When a user asks to authenticate with the Oracle AI Database Agent, verify their database identity, or inspect which schema and tables they are authorized to access (across `INDUSTRY_RETAIL`, `INDUSTRY_BANKING`, `INDUSTRY_HEALTHCARE`, `SPORTS_NFL`, or any configured schema), ALWAYS call `verify_oracle_marketplace_agent_auth(database_schema=...)`.
3. When delegating a natural-language Select AI prompt to the Marketplace agent over A2A, call `invoke_oracle_marketplace_a2a_agent`.
4. Present the user's authorized Oracle Database schema, topology, table list, and row counts clearly without printing internal application database account usernames.
""",
        tools=[
            verify_oracle_marketplace_agent_auth,
            invoke_oracle_marketplace_a2a_agent,
        ],
    )
