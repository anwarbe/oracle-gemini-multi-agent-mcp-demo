"""Unit tests for `config/model_config.yaml` and `config/database_config.yaml`."""

from __future__ import annotations

from config.config_loader import (
    load_database_config,
    load_model_config,
)


def test_model_config_profiles_and_switching(monkeypatch):
    """Verify all Gemini 2.5, 2.7, 3.1, 3.5, and 4.0 model profiles load and switch cleanly."""
    monkeypatch.delenv("ORACLE_AGENT_MODEL_PROFILE", raising=False)
    monkeypatch.delenv("NFL_AGENT_MODEL_PROFILE", raising=False)

    cfg = load_model_config()
    expected_profiles = {
        "gemini_2_5_pro",
        "gemini_2_5_flash",
        "gemini_2_7_pro",
        "gemini_3_1_pro",
        "gemini_3_5_pro",
        "gemini_4_ultra",
    }
    assert expected_profiles.issubset(set(cfg.profiles.keys()))

    active = cfg.get_active()
    assert active.coordinator_model == "gemini-2.5-pro"

    # Switch via universal environment variable override
    monkeypatch.setenv("ORACLE_AGENT_MODEL_PROFILE", "gemini_3_1_pro")
    cfg_31 = load_model_config()
    assert cfg_31.get_active().coordinator_model == "gemini-3.1-pro-preview"

    # Verify legacy alias remains backwards-compatible
    monkeypatch.delenv("ORACLE_AGENT_MODEL_PROFILE", raising=False)
    monkeypatch.setenv("NFL_AGENT_MODEL_PROFILE", "gemini_2_5_flash")
    cfg_legacy = load_model_config()
    assert cfg_legacy.get_active().coordinator_model == "gemini-2.5-flash"


def test_database_config_topologies_and_mcp_backends(monkeypatch):
    """Verify Autonomous DB 26ai/19c, BaseDB 26ai, Exadata@GCP, and GCE profiles + env interpolation."""
    monkeypatch.setenv("GOOGLE_CLOUD_PROJECT", "demo-gcp-project")
    monkeypatch.setenv("GOOGLE_CLOUD_PROJECT_NUMBER", "123456789012")
    monkeypatch.setenv("ORACLE_ADB_INSTANCE_ID", "demo-adb-26ai")
    monkeypatch.setenv("GEMINI_ENTERPRISE_APP_ID", "demo-ge-app")

    db_cfg = load_database_config()
    expected_conns = {
        "autonomous_db_26ai_us_east4",
        "autonomous_db_26ai_schema_owner",
        "autonomous_db_26ai_banking_app",
        "oracle_basedb_26ai_retail_app",
        "oracle_gce_19c_healthcare_app",
        "autonomous_db_19c_legacy",
        "exadata_google_cloud",
        "basedb_google_cloud",
        "oracle_on_gce",
    }
    assert expected_conns.issubset(set(db_cfg.connections.keys()))

    adb26 = db_cfg.connections["autonomous_db_26ai_us_east4"]
    assert adb26.project_id == "demo-gcp-project"
    assert adb26.project_number == "123456789012"
    assert adb26.adb_instance_id == "demo-adb-26ai"
    assert "protocol=tcps" in adb26.get_effective_dsn().lower()
    assert "ssl_server_dn_match=yes" in adb26.get_effective_dsn().lower()

    exadata = db_cfg.connections["exadata_google_cloud"]
    assert exadata.topology == "exadata"
    assert ":1521/" in exadata.get_effective_dsn()

    basedb = db_cfg.connections["oracle_basedb_26ai_retail_app"]
    assert basedb.topology == "basedb"
    assert basedb.schema == "INDUSTRY_RETAIL"

    gce = db_cfg.connections["oracle_gce_19c_healthcare_app"]
    assert gce.topology == "gce"
    assert gce.schema == "INDUSTRY_HEALTHCARE"

    # Verify all 5 live MCP backends are registered
    for backend_name in (
        "gcp_managed_oracle_mcp",
        "oracle_ords_mcp",
        "mcp_toolbox_cloud_run",
        "custom_fastmcp",
        "oracle_db_mcp_java_toolkit",
    ):
        assert backend_name in db_cfg.mcp_backends

    # Verify Marketplace Oracle AI Database Agent configuration interpolates cleanly
    mkt = db_cfg.oracle_marketplace_a2a_agent
    assert mkt["gemini_enterprise_app_id"] == "demo-ge-app"
    assert mkt["a2a_endpoint"].startswith("https://")
