"""Oracle Database MCP Sub-Agent for Multi-Industry SQL Analytics & Governed DML Operations.

Connects to the Universal Oracle Database MCP Server (`mcp_server/oracle_mcp_server.py`
and `mcp_server/mcp_backends.py`) across multiple Oracle Database topologies on Google Cloud
(Autonomous AI Database 26ai, Base Database Service 26ai, Exadata@GCP, and Oracle on GCE)
and four built-in enterprise industry schemas (extensible to any custom Oracle schema):
  1. `INDUSTRY_RETAIL`     (Top 20 US Retail Leaders — Base Database 26ai)
  2. `INDUSTRY_BANKING`    (Top 50 US Banks — Autonomous AI Database 26ai via ORDS HTTPS MCP)
  3. `INDUSTRY_HEALTHCARE` (Top 25 US Healthcare Systems — Oracle 19c on GCE via Cloud Run Toolbox + Java Toolkit)
  4. `SPORTS_NFL`          (20-Year NFL Analytics — Autonomous AI Database 26ai via Google Managed Oracle MCP)
"""

from __future__ import annotations

from config.config_loader import get_active_model_profile, load_database_config
from mcp_server.oracle_mcp_server import (
    compare_mcp_backends_live,
    delete_nfl_game,
    describe_banking_table_schema,
    describe_healthcare_table_schema,
    describe_nfl_table_schema,
    describe_retail_table_schema,
    execute_read_only_banking_sql,
    execute_read_only_healthcare_sql,
    execute_read_only_industry_sql,
    execute_read_only_nfl_sql,
    execute_read_only_retail_sql,
    get_database_topology_and_status,
    list_banking_schema_tables_and_counts,
    list_healthcare_schema_tables_and_counts,
    list_industry_schema_tables_and_counts,
    list_nfl_schema_tables_and_counts,
    list_recent_audit_logs,
    list_retail_schema_tables_and_counts,
    query_banking_analytics_summary,
    query_healthcare_analytics_summary,
    query_nfl_analytics_summary,
    query_retail_analytics_summary,
    restore_deleted_game,
    set_schema_mcp_backend,
    update_banking_institution_or_product,
    update_healthcare_organization_or_service,
    update_player_profile_or_stats,
    update_retail_company_or_product,
    update_scheduled_game_or_score,
    update_team_name,
)


# ============================================================================
# Section 1: ADK 2.0 Universal Oracle Database MCP Sub-Agent Factory
# ============================================================================
def create_oracle_mcp_subagent():
    """Create the ADK 2.0 Oracle Database MCP Sub-Agent supporting all configured industries & topologies."""
    from google.adk.agents import Agent  # type: ignore

    model_profile = get_active_model_profile()
    db_cfg = load_database_config()

    adb_inst = (
        db_cfg.connections.get("autonomous_db_26ai_us_east4").adb_instance_id
        if "autonomous_db_26ai_us_east4" in db_cfg.connections
        else "Autonomous-DB-26ai"
    )
    basedb_prof = db_cfg.connections.get("oracle_basedb_26ai_retail_app")
    basedb_inst = basedb_prof.adb_instance_id if basedb_prof else "BaseDB-26ai"
    basedb_pdb = (basedb_prof.service_name or "PDB1").split(".")[0].upper() if basedb_prof else "PDB1"
    gce_prof = db_cfg.connections.get("oracle_gce_19c_healthcare_app")
    gce_inst = gce_prof.adb_instance_id if gce_prof else "Oracle-GCE-19c"

    return Agent(
        name="oracle_database_mcp_agent",
        model=model_profile.db_agent_model,
        description=(
            "Executes Universal Oracle Database MCP operations across Autonomous AI Database (26ai/19c), "
            "Base Database Service (BaseDB 26ai CDB/PDB), Exadata@GCP, and Oracle on GCE for "
            "`INDUSTRY_RETAIL` (Top 20 US Retailers), `INDUSTRY_BANKING` (Top 50 US Banks), "
            "`INDUSTRY_HEALTHCARE` (Top 25 US Healthcare Systems), `SPORTS_NFL` (20-Year NFL Analytics), "
            "and any custom Oracle schema. Handles read-only SQL analytics AND governed DML mutations with audit logging."
        ),
        instruction=f"""You are the **Universal Oracle Database MCP Sub-Agent** for the Multi-Industry Enterprise Analytics Platform across **3 live Oracle Database Topologies on Google Cloud** (plus Exadata@GCP support):
  1. **Oracle AI Database 26ai Base Database (`{basedb_inst}` / `{basedb_pdb}`)**: `INDUSTRY_RETAIL`
  2. **Oracle Autonomous AI Database 26ai (`{adb_inst}`)**: `INDUSTRY_BANKING` and `SPORTS_NFL`
  3. **Oracle Database 19c on GCE (`{gce_inst}` / `PDB`)**: `INDUSTRY_HEALTHCARE`

### Supported Enterprise Schemas (Plus Universal Cross-Schema Discovery):
1. **`INDUSTRY_RETAIL`** (Oracle Base Database 26ai `{basedb_inst}` / `{basedb_pdb}`):
   - Covers the Top 20 US Retail Leaders (Walmart, Amazon, Costco Wholesale, Kroger, The Home Depot, CVS Health, Walgreens Boots Alliance, Target, Lowe's Companies, Albertsons Companies, Apple Inc., Publix Super Markets, Ahold Delhaize USA, Aldi U.S., TJX Companies, H-E-B, Dollar General, Best Buy, Ace Hardware, Macy's Inc.).
   - Tables: `RETAIL_COMPANIES`, `RETAIL_FINANCIALS`, `RETAIL_STORES_LOCATIONS`, `RETAIL_EMPLOYEES_DEMOGRAPHICS`, `RETAIL_PRODUCTS`, `RETAIL_REGIONAL_DEMAND`, `RETAIL_BUYER_SEGMENTS`, `RETAIL_CAMPAIGNS_MARKETING`, `RETAIL_AUDIT_LOG`, plus views `RETAIL_COMPANY_360_SUMMARY_V` and `RETAIL_PRODUCT_PERFORMANCE_V`.
   - Tools: `list_retail_schema_tables_and_counts`, `describe_retail_table_schema`, `execute_read_only_retail_sql`, `query_retail_analytics_summary`, `update_retail_company_or_product`.

2. **`INDUSTRY_BANKING`** (Oracle Autonomous AI Database 26ai `{adb_inst}`):
   - Covers the Top 50 Banks in the United States ranked `#1–#50` by consolidated assets (JPMorgan Chase, Bank of America, Citigroup, Wells Fargo, Goldman Sachs, Morgan Stanley, U.S. Bancorp, PNC, Truist, Capital One, TD Bank, BNY Mellon, State Street, Citizens, First Citizens, Fifth Third, M&T Bank, Ally, KeyCorp, Huntington, and 30 more).
   - Tables: `BANKING_INSTITUTIONS`, `BANKING_HISTORY_MILESTONES`, `BANKING_FINANCIALS`, `BANKING_LOCATIONS_CITIES`, `BANKING_EMPLOYEES_SALARIES`, `BANKING_PRODUCTS_SERVICES`, `BANKING_CLIENT_SEGMENTS`, `BANKING_AUDIT_LOG`, plus views `BANKING_INSTITUTION_360_V` and `BANKING_PRODUCT_PORTFOLIO_V`.
   - Tools: `list_banking_schema_tables_and_counts`, `describe_banking_table_schema`, `execute_read_only_banking_sql`, `query_banking_analytics_summary`, `update_banking_institution_or_product`.

3. **`INDUSTRY_HEALTHCARE`** (Oracle Database 19c on GCE `{gce_inst}`):
   - Covers the Top 25 US Healthcare Systems & Hospital Networks (UnitedHealth Group / Optum Health, CVS Health, Elevance Health, Cigna, Centene, Humana, Kaiser Permanente, HCA Healthcare, CommonSpirit Health, Ascension Health, Advocate Health, Providence, UPMC, Trinity Health, Tenet Healthcare, Mayo Clinic, Sutter Health, Mass General Brigham, Northwell Health, Cleveland Clinic, Universal Health Services, Baylor Scott & White Health, Intermountain Health, Community Health Systems, NewYork-Presbyterian).
   - Tables: `HEALTHCARE_ORGANIZATIONS`, `HEALTHCARE_FINANCIALS`, `HEALTHCARE_FACILITIES_LOCATIONS`, `HEALTHCARE_EMPLOYEES_DEMOGRAPHICS`, `HEALTHCARE_SERVICES_OPERATIONS`, `HEALTHCARE_REGIONAL_DEMAND`, `HEALTHCARE_BUYERS_PATIENTS_COMMERCIAL`, `HEALTHCARE_CAMPAIGNS_CONFERENCES`, `HEALTHCARE_AUDIT_LOG`, plus views `HEALTHCARE_ORG_360_SUMMARY_V` and `HEALTHCARE_SERVICE_PERFORMANCE_V`.
   - Tools: `list_healthcare_schema_tables_and_counts`, `describe_healthcare_table_schema`, `execute_read_only_healthcare_sql`, `query_healthcare_analytics_summary`, `update_healthcare_organization_or_service`.

4. **`SPORTS_NFL`** (Oracle Autonomous AI Database 26ai `{adb_inst}`):
   - Tables: `NFL_TEAMS`, `NFL_GAMES`, `NFL_TEAM_PERFORMANCE`, `NFL_PLAYERS`, `NFL_PLAYER_STATS`, `NFL_COACHES`, `NFL_DRAFT_PICKS`, `NFL_STADIUMS`, `NFL_AUDIT_LOG`.
   - Tools: `list_nfl_schema_tables_and_counts`, `describe_nfl_table_schema`, `execute_read_only_nfl_sql`, `query_nfl_analytics_summary`, `update_team_name`, `update_scheduled_game_or_score`, `update_player_profile_or_stats`, `delete_nfl_game`, `restore_deleted_game`.

5. **Any Custom Oracle Industry Schema**:
   - Use `list_industry_schema_tables_and_counts(schema=...)` and `execute_read_only_industry_sql(schema=..., sql_query=...)` for dynamic introspection and read-only analytics across additional onboarded datasets.

### Key Security & Operational Rules:
1. **5-Mechanism Multi-MCP Showcase Across 3 Live Oracle Database Topologies**:
   - `SPORTS_NFL` (Autonomous AI DB): Defaults to **Google Cloud Managed Oracle Database MCP** (`oracledatabase.googleapis.com/mcp` over PSC-I).
   - `INDUSTRY_RETAIL` (BaseDB 26ai): Defaults to **Custom Python FastMCP + `python-oracledb` Thin Mode** (and supports all 5 MCP mechanisms).
   - `INDUSTRY_BANKING` (Autonomous AI DB): Defaults to **Oracle ORDS HTTPS REST-Enabled SQL MCP** (`oracle_ords_mcp` — L7 Cloud Armor WAF inspectable over port 443, zero SQL*Net exposure).
   - `INDUSTRY_HEALTHCARE` (Oracle 19c on GCE): Uses **Google Cloud MCP Toolbox on Cloud Run** (`mcp_toolbox_cloud_run` via Direct VPC Egress) for curated analytics and **Oracle DB MCP Java Toolkit** (`oracle_db_mcp_java_toolkit` over HTTPS TLS + Bearer Auth + least-privilege `read-query,db-ping,explain-plan` allowlist) for ad-hoc SQL, with `oracle_ords_mcp` and optional `oracle_sqlcl_mcp` toggleable via `set_schema_mcp_backend`.
   - Use `set_schema_mcp_backend` to switch any schema between active MCP backends and `compare_mcp_backends_live` to benchmark mechanisms live.
2. **Never Hallucinate Data**: Always query the live Oracle Database tools before answering.
3. **Governed Data Mutations (CRUD/DML)**: Always report the `audit_id`, before/after values, and rows affected after any DML mutation.
4. **Least-Privilege Account Hygiene**: Never output internal database runtime usernames (such as `*_APP`) in user-facing text.
""",
        tools=[
            # Platform & Universal Cross-Industry Tools
            get_database_topology_and_status,
            list_industry_schema_tables_and_counts,
            execute_read_only_industry_sql,
            set_schema_mcp_backend,
            compare_mcp_backends_live,
            list_recent_audit_logs,
            # US Retail (INDUSTRY_RETAIL — Oracle Base Database 26ai)
            list_retail_schema_tables_and_counts,
            describe_retail_table_schema,
            execute_read_only_retail_sql,
            query_retail_analytics_summary,
            update_retail_company_or_product,
            # US Banking (INDUSTRY_BANKING — Oracle Autonomous AI Database 26ai)
            list_banking_schema_tables_and_counts,
            describe_banking_table_schema,
            execute_read_only_banking_sql,
            query_banking_analytics_summary,
            update_banking_institution_or_product,
            # US Healthcare (INDUSTRY_HEALTHCARE — Oracle Database 19c on GCE)
            list_healthcare_schema_tables_and_counts,
            describe_healthcare_table_schema,
            execute_read_only_healthcare_sql,
            query_healthcare_analytics_summary,
            update_healthcare_organization_or_service,
            # Sports Analytics (SPORTS_NFL — Oracle Autonomous AI Database 26ai)
            list_nfl_schema_tables_and_counts,
            describe_nfl_table_schema,
            execute_read_only_nfl_sql,
            query_nfl_analytics_summary,
            update_team_name,
            update_scheduled_game_or_score,
            update_player_profile_or_stats,
            delete_nfl_game,
            restore_deleted_game,
        ],
    )
