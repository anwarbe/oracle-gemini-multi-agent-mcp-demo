"""Deploy the ADK 2.0 Multi-Industry Coordinator Agent to Vertex AI Agent Engine.

Packages `agents.agent.root_agent` (along with `config` and `mcp_server`) into
Vertex AI Agent Engine with OpenTelemetry Cloud Tracing enabled so it can be
registered directly inside Gemini Enterprise across all 4 enterprise schemas
(`INDUSTRY_RETAIL`, `INDUSTRY_BANKING`, `INDUSTRY_HEALTHCARE`, `SPORTS_NFL`).

Usage:
  export GOOGLE_CLOUD_PROJECT="your-gcp-project-id"
  export GOOGLE_CLOUD_PROJECT_NUMBER="123456789012"
  export GEMINI_ENTERPRISE_APP_ID="your-gemini-enterprise-app-id"
  .venv/bin/python scripts/deploy_to_agent_engine.py --dry-run
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config.config_loader import get_connection_profile, load_database_config


# ============================================================================
# Section 1: Optional Credential Preservation Helper (Existing Deployments)
# ============================================================================
def _fetch_existing_reasoning_engine_password(
    project_id: str,
    location: str,
    agent_engine_id: str,
) -> str:
    """Preserve `ORACLE_DB_PASSWORD` from an existing Reasoning Engine if not set locally."""
    if not agent_engine_id or not project_id or project_id == "your-gcp-project-id":
        return ""
    try:
        import google.auth
        import google.auth.transport.requests
        import requests

        creds, _ = google.auth.default()
        creds.refresh(google.auth.transport.requests.Request())
        url = (
            f"https://{location}-aiplatform.googleapis.com/v1beta1/"
            f"projects/{project_id}/locations/{location}/reasoningEngines/{agent_engine_id}"
        )
        resp = requests.get(
            url,
            headers={"Authorization": f"Bearer {creds.token}"},
            timeout=15,
        )
        if resp.status_code == 200:
            envs = resp.json().get("spec", {}).get("deploymentSpec", {}).get("env", [])
            for item in envs:
                if item.get("name") == "ORACLE_DB_PASSWORD" and item.get("value"):
                    return item["value"]
    except Exception:
        pass
    return ""


# ============================================================================
# Section 2: Vertex AI Agent Engine Packaging & Deployment
# ============================================================================
def deploy_agent_engine(
    project_id: str = "",
    location: str = "",
    staging_bucket: str = "",
    display_name: str = "Gemini & Oracle Multi-Industry Coordinator (Retail, Banking, Healthcare, Sports NFL)",
    agent_engine_id: str = "",
    dry_run: bool = False,
) -> dict:
    """Package and deploy `root_agent` to Vertex AI Agent Engine using Secret Manager / env credentials."""
    from agents.agent import root_agent
    from mcp_server.db_connector import _resolve_secret_manager_password

    db_cfg = load_database_config()
    eff_project_id = project_id or os.environ.get("GOOGLE_CLOUD_PROJECT", "")
    eff_project_number = os.environ.get("GOOGLE_CLOUD_PROJECT_NUMBER", "")
    eff_location = location or os.environ.get("GOOGLE_CLOUD_LOCATION", "us-east4")
    eff_engine_id = agent_engine_id or os.environ.get("VERTEX_AGENT_ENGINE_ID", "")
    eff_ge_app_id = os.environ.get(
        "GEMINI_ENTERPRISE_APP_ID",
        db_cfg.oracle_marketplace_a2a_agent.get("gemini_enterprise_app_id", "your-gemini-enterprise-app-id"),
    )
    eff_staging_bucket = staging_bucket or os.environ.get(
        "AGENT_ENGINE_STAGING_BUCKET",
        f"gs://oracle-agent-staging-{eff_project_id or 'your-project'}",
    )

    if not dry_run and (not eff_project_id or eff_project_id == "your-gcp-project-id"):
        raise RuntimeError(
            "GOOGLE_CLOUD_PROJECT (or --project-id) must be set for live Vertex AI Agent Engine deployment."
        )

    profile = get_connection_profile("autonomous_db_26ai_us_east4")
    db_user = os.environ.get("ORACLE_DB_USER") or profile.username or "SPORTS_NFL_APP"
    db_schema = os.environ.get("ORACLE_DB_SCHEMA") or profile.schema or "SPORTS_NFL"

    # Resolve optional Secret Manager secrets only when configured via environment variables
    db_secret_resource = os.environ.get("ORACLE_DB_PASSWORD_SECRET", "")
    toolkit_secret_resource = os.environ.get("ORACLE_DB_TOOLKIT_AUTH_TOKEN_SECRET", "")

    secret_pw = _resolve_secret_manager_password(db_secret_resource) if db_secret_resource else ""
    toolkit_auth_token = os.environ.get("ORACLE_DB_TOOLKIT_AUTH_TOKEN") or (
        _resolve_secret_manager_password(toolkit_secret_resource) if toolkit_secret_resource else ""
    )
    existing_re_pw = (
        _fetch_existing_reasoning_engine_password(eff_project_id, eff_location, eff_engine_id)
        if not dry_run
        else ""
    )
    db_password = (
        os.environ.get("ORACLE_DB_PASSWORD")
        or secret_pw
        or existing_re_pw
        or profile.password
        or ""
    )
    retail_pw = os.environ.get("ORACLE_RETAIL_APP_PASSWORD") or secret_pw or db_password
    banking_pw = os.environ.get("ORACLE_BANKING_APP_PASSWORD") or secret_pw or db_password
    healthcare_pw = os.environ.get("ORACLE_HEALTHCARE_APP_PASSWORD") or secret_pw or db_password
    db_dsn = os.environ.get("ORACLE_DB_DSN") or profile.dsn or ""

    env_vars = {
        "GOOGLE_GENAI_USE_VERTEXAI": "true",
        "GOOGLE_CLOUD_PROJECT": eff_project_id,
        "GOOGLE_CLOUD_PROJECT_NUMBER": eff_project_number,
        "GOOGLE_CLOUD_LOCATION": eff_location,
        "ORACLE_CONNECTION_PROFILE": os.environ.get("ORACLE_CONNECTION_PROFILE", "autonomous_db_26ai_us_east4"),
        "ORACLE_DB_USER": db_user,
        "ORACLE_DB_SCHEMA": db_schema,
        "ORACLE_DB_PASSWORD": db_password,
        "ORACLE_RETAIL_APP_PASSWORD": retail_pw,
        "ORACLE_BANKING_APP_PASSWORD": banking_pw,
        "ORACLE_HEALTHCARE_APP_PASSWORD": healthcare_pw,
        "ORACLE_DB_TOOLKIT_AUTH_TOKEN": toolkit_auth_token,
        "ORACLE_DB_DSN": db_dsn,
        "GEMINI_ENTERPRISE_APP_ID": eff_ge_app_id,
    }

    deployment_spec = {
        "project_id": eff_project_id or "<unset>",
        "project_number": eff_project_number or "<unset>",
        "location": eff_location,
        "staging_bucket": eff_staging_bucket,
        "agent_engine_id": eff_engine_id or "<new>",
        "display_name": display_name,
        "agent_name": root_agent.name,
        "model": root_agent.model,
        "sub_agents": [sa.name for sa in getattr(root_agent, "sub_agents", [])],
        "extra_packages": ["config", "mcp_server"],
        "env_vars": {
            k: ("***REDACTED***" if ("PASSWORD" in k or "TOKEN" in k or "SECRET" in k) else v)
            for k, v in env_vars.items()
        },
    }

    if dry_run:
        print("[Dry Run] Vertex AI Agent Engine Deployment Manifest:")
        print(json.dumps(deployment_spec, indent=2))
        return deployment_spec

    from google.adk.cli import cli_deploy  # type: ignore

    # Write ephemeral `.env` with owner-only permissions (0600) and always shred on exit
    with tempfile.NamedTemporaryFile(mode="w", suffix=".env", delete=False) as tf:
        temp_env_path = tf.name
        os.chmod(temp_env_path, 0o600)
        for key, val in env_vars.items():
            if val:
                escaped = str(val).replace("'", "'\"'\"'")
                tf.write(f"{key}='{escaped}'\n")

    try:
        cli_deploy.to_agent_engine(
            agent_folder=str(PROJECT_ROOT / "agents"),
            project=eff_project_id,
            region=eff_location,
            agent_engine_id=eff_engine_id or None,
            display_name=display_name,
            description=root_agent.description,
            env_file=temp_env_path,
            extra_packages=["config", "mcp_server"],
            otel_to_cloud=True,
        )
    finally:
        if os.path.exists(temp_env_path):
            os.remove(temp_env_path)

    return deployment_spec


# ============================================================================
# Section 3: CLI Entrypoint
# ============================================================================
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Deploy ADK 2.0 Multi-Industry Coordinator to Vertex AI Agent Engine")
    parser.add_argument("--project-id", default=os.environ.get("GOOGLE_CLOUD_PROJECT", ""))
    parser.add_argument("--location", default=os.environ.get("GOOGLE_CLOUD_LOCATION", "us-east4"))
    parser.add_argument("--staging-bucket", default=os.environ.get("AGENT_ENGINE_STAGING_BUCKET", ""))
    parser.add_argument("--agent-engine-id", default=os.environ.get("VERTEX_AGENT_ENGINE_ID", ""))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    deploy_agent_engine(
        project_id=args.project_id,
        location=args.location,
        staging_bucket=args.staging_bucket,
        agent_engine_id=args.agent_engine_id,
        dry_run=args.dry_run,
    )
