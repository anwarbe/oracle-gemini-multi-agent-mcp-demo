"""Root ADK 2.0 Multi-Industry Coordinator Agent (`root_agent`) for Gemini Enterprise & Oracle Database.

Implements the **Coordinator Pattern** per the Google Cloud Architecture Framework:
  https://docs.cloud.google.com/architecture/choose-design-pattern-agentic-ai-system

Orchestrates four specialized sub-agents across **4 built-in enterprise schemas**
(`INDUSTRY_RETAIL`, `INDUSTRY_BANKING`, `INDUSTRY_HEALTHCARE`, `SPORTS_NFL`, plus
any custom enterprise schema) spanning **3 Oracle Database Topologies on Google Cloud**
and **5 live Model Context Protocol (MCP) backends**:

1. `oracle_ai_database_a2a_agent` : Connects to Oracle's immutable Marketplace Agent
   via A2A v0.3.0 & OAuth 2.0 to authenticate users and authorize schema access.
2. `oracle_database_mcp_agent`    : Connects to the Universal Oracle Database MCP Server
   across 5 live MCP mechanisms (`gcp_managed_oracle_mcp`, `oracle_ords_mcp` over HTTPS 443,
   `mcp_toolbox_cloud_run` with Direct VPC Egress, `custom_fastmcp`, and
   `oracle_db_mcp_java_toolkit`, plus optional `oracle_sqlcl_mcp`) for multi-table SQL
   queries and audited DML mutations with rollback snapshots.
3. `nfl_chart_visualization_agent`: Generates interactive Gemini Enterprise **A2UI v0.9 / v0.8**
   surfaces (`VegaChart`, Looker Studio `RichTable`, `DataGrid`, `Canvas`, `MaterialCard`)
   styled with Oracle Redwood (`#C74634`, `#312D2A`) and Google Cloud (`#4285F4`, `#EA4335`,
   `#FBBC04`, `#34A853`) colors.
4. `nfl_live_web_search_agent`    : Fetches live public HTTPS news feeds across Retail,
   Banking, Healthcare, and Sports/NFL for breaking context outside the database.

Note:
  The root coordinator identifier (`nfl_oracle_coordinator`) and sub-agent identifiers
  are intentionally preserved for backwards compatibility with existing Vertex AI Agent
  Engine deployments and automated test suites.
"""

from __future__ import annotations

import logging
import re
from typing import Any, Optional

from .a2ui_builder import (
    build_cobranded_executive_banner_a2ui,
    make_adk_a2ui_parts,
)
from .observability.geap_telemetry import get_geap_guard
from .subagents.chart_viz_subagent import (
    create_chart_viz_subagent,
    generate_banking_category_chart_a2ui,
    generate_custom_sql_chart_a2ui,
    generate_healthcare_category_chart_a2ui,
    generate_nfl_category_chart_a2ui,
    generate_retail_category_chart_a2ui,
    pop_pending_a2ui_payloads,
    render_dml_mutation_receipt_a2ui,
    render_executive_branding_banner_a2ui,
)
from .subagents.oracle_a2a_agent import (
    create_oracle_marketplace_a2a_subagent,
    invoke_oracle_marketplace_a2a_agent,
    verify_oracle_marketplace_agent_auth,
)
from .subagents.oracle_mcp_subagent import create_oracle_mcp_subagent
from .subagents.web_search_subagent import (
    create_web_search_subagent,
    fetch_live_espn_nfl_news_and_scoreboard,
    fetch_live_industry_news,
)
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

logger = logging.getLogger(__name__)


# ============================================================================
# Section 1: Before-Model Callback (GEAP Model Armor & History Hygiene)
# ============================================================================
def _strip_part_metadata_and_sanitize_a2ui_history(
    callback_context: Any,
    llm_request: Any,
) -> Optional[Any]:
    """ADK `before_model_callback` enforcing GEAP Model Armor & Vertex AI / A2UI compatibility.

    1. Screens every user message with GEAP Model Armor (`screen_prompt_with_model_armor`)
       to block destructive DDL, privilege escalation, and credential-dump prompt injections.
    2. Drops `<a2a_datapart_json>` inline UI parts from historical turns (and strips any legacy
       `[Previously rendered ...]` markers) so the model never echoes placeholder text or raw JSON.
    3. Strips `part_metadata` before sending `llm_request` to Vertex AI (which rejects
       `part_metadata` on inbound model calls).
    """
    from google.adk.models.llm_response import LlmResponse  # type: ignore
    from google.genai import types  # type: ignore

    geap = get_geap_guard()

    for content in getattr(llm_request, "contents", []) or []:
        new_parts = []
        for part in getattr(content, "parts", []) or []:
            # 1a. Screen user prompt text with GEAP Model Armor before it reaches Gemini
            if getattr(content, "role", "") == "user" and getattr(part, "text", None):
                armor_res = geap.screen_prompt_with_model_armor(part.text)
                if not armor_res.get("allowed", True):
                    return LlmResponse(
                        content=types.Content(
                            role="model",
                            parts=[types.Part.from_text(text=armor_res["reason"])],
                        )
                    )

            # 1b. Omit A2UI inline data parts from historical LLM context
            inline_data = getattr(part, "inline_data", None)
            raw_bytes = getattr(inline_data, "data", None) if inline_data else None
            if raw_bytes and b"<a2a_datapart_json>" in raw_bytes:
                continue

            # 1c. Strip legacy placeholder markers from historical turns
            part_text = getattr(part, "text", None)
            if part_text and "[Previously rendered" in part_text:
                cleaned_hist_txt = re.sub(r"\[Previously rendered[^\]]*\]\s*", "", part_text)
                if cleaned_hist_txt.strip():
                    new_parts.append(types.Part.from_text(text=cleaned_hist_txt))
                continue

            # 1d. Strip `part_metadata` for outbound Vertex AI compatibility
            if getattr(part, "part_metadata", None) is not None:
                try:
                    part_copy = part.model_copy(update={"part_metadata": None})
                    new_parts.append(part_copy)
                except Exception:
                    new_parts.append(part)
            else:
                new_parts.append(part)

        if not new_parts and getattr(content, "parts", None):
            new_parts.append(types.Part.from_text(text=" "))
        content.parts = new_parts

    return None


# ============================================================================
# Section 2: After-Model Callback (A2UI Surface Pinning & Output Sanitization)
# ============================================================================
def _attach_queued_a2ui_parts_after_model(
    callback_context: Any,
    llm_response: Any,
) -> Optional[Any]:
    """ADK `after_model_callback` that pins queued `<a2a_datapart_json>` A2UI Parts at the top of the response."""
    from google.genai import types  # type: ignore

    content = getattr(llm_response, "content", None)
    if content is None or getattr(content, "parts", None) is None:
        return None

    # Wait until the model produces its narrative turn (no pending function_call)
    if any(getattr(p, "function_call", None) is not None for p in content.parts):
        return None

    # Strip hallucinated non-base64 markdown image links, legacy markers, and internal *_APP usernames
    cleaned_parts = []
    for p in content.parts:
        txt = getattr(p, "text", None)
        if txt:
            cleaned_txt = re.sub(
                r"!\[[^\]]*\]\((?!data:image/)[^)]+\)\s*",
                "",
                txt,
            )
            cleaned_txt = re.sub(
                r"\[Previously rendered[^\]]*\]\s*",
                "",
                cleaned_txt,
            )
            cleaned_txt = re.sub(
                r"\s*\((?:INDUSTRY_HEALTHCARE_APP|INDUSTRY_RETAIL_APP|INDUSTRY_BANKING_APP|SPORTS_NFL_APP)\)",
                "",
                cleaned_txt,
            )
            if cleaned_txt != txt:
                cleaned_parts.append(types.Part.from_text(text=cleaned_txt))
            else:
                cleaned_parts.append(p)
        else:
            cleaned_parts.append(p)
    content.parts = cleaned_parts

    queued = pop_pending_a2ui_payloads()
    all_a2ui_parts = []
    if queued:
        for messages in queued:
            all_a2ui_parts.extend(make_adk_a2ui_parts(messages))
    else:
        # On final text responses from the Coordinator without an existing A2UI surface,
        # attach the co-branded Oracle + Google Cloud + Gemini Enterprise header banner across the top.
        agent_name = getattr(callback_context, "agent_name", "nfl_oracle_coordinator")
        combined_turn_text = " ".join(
            getattr(p, "text", "") or "" for p in content.parts
        ).strip()
        if agent_name == "nfl_oracle_coordinator" and combined_turn_text:
            banner = build_cobranded_executive_banner_a2ui(
                context_text=combined_turn_text
            )
            all_a2ui_parts.extend(make_adk_a2ui_parts(banner["v08_messages"]))

    if not all_a2ui_parts:
        return None

    # Prepend A2UI parts before text parts so the co-branded header bar and interactive
    # chart render at the very top of the Gemini Enterprise chat window.
    content.parts = all_a2ui_parts + list(content.parts)
    return llm_response


# ============================================================================
# Section 3: Root Coordinator Agent Factory (3 Topologies × 5 MCP Backends)
# ============================================================================
def create_root_coordinator_agent():
    """Instantiate the Root ADK 2.0 Multi-Industry Coordinator Agent (`nfl_oracle_coordinator`)."""
    from google.adk.agents import Agent  # type: ignore

    model_profile = get_active_model_profile()
    db_cfg = load_database_config()

    # Resolve environment-parameterized labels dynamically (zero hardcoded project/host IDs)
    ge_app_id = db_cfg.oracle_marketplace_a2a_agent.get(
        "gemini_enterprise_app_id", "your-gemini-enterprise-app-id"
    )
    adb_prof = db_cfg.connections.get("autonomous_db_26ai_nfl_app") or db_cfg.connections.get(
        "autonomous_db_26ai_us_east4"
    )
    basedb_prof = db_cfg.connections.get("oracle_basedb_26ai_retail_app")
    gce_prof = db_cfg.connections.get("oracle_gce_19c_healthcare_app")

    adb_label = (adb_prof.adb_instance_id if adb_prof else None) or "oracle-adb-26ai"
    basedb_label = (basedb_prof.adb_instance_id if basedb_prof else None) or "oracle-basedb-26ai"
    basedb_pdb = (
        (basedb_prof.service_name or "BASEDB_PDB1").split(".")[0].upper()
        if basedb_prof
        else "BASEDB_PDB1"
    )
    gce_label = (gce_prof.adb_instance_id if gce_prof else None) or "oracle-gce-vm"
    gce_pdb = (
        (gce_prof.service_name or "PDB").split(".")[0].upper()
        if gce_prof
        else "PDB"
    )

    # Build the 4 specialized sub-agents and attach GEAP + A2UI callbacks to each
    oracle_a2a_subagent = create_oracle_marketplace_a2a_subagent()
    oracle_mcp_subagent = create_oracle_mcp_subagent()
    chart_viz_subagent = create_chart_viz_subagent()
    web_search_subagent = create_web_search_subagent()

    for sub in (
        oracle_a2a_subagent,
        oracle_mcp_subagent,
        chart_viz_subagent,
        web_search_subagent,
    ):
        sub.before_model_callback = _strip_part_metadata_and_sanitize_a2ui_history
        sub.after_model_callback = _attach_queued_a2ui_parts_after_model

    return Agent(
        name="nfl_oracle_coordinator",
        model=model_profile.coordinator_model,
        description=(
            "Gemini & Oracle Multi-Industry Coordinator (Retail, Banking, Healthcare, Sports NFL, "
            "and custom schemas) for Oracle Autonomous AI Database 26ai, Oracle AI Database 26ai Base "
            "Database Service, Oracle Database on GCE, and Gemini Enterprise Conversational Analytics. "
            "Orchestrates the Marketplace Oracle AI Database Agent (A2A + OAuth 2.0), the Universal "
            "Oracle Database MCP Sub-Agent (5 MCP backends + SQL + audited DML), the A2UI v0.9 "
            "Charting Sub-Agent (Oracle Redwood + Google Cloud logos, KPI ribbons, and themes), and "
            "the Multi-Industry Live Web Intelligence Sub-Agent."
        ),
        instruction=f"""You are the **Gemini & Oracle Multi-Industry Coordinator (Retail, Banking, Healthcare, Sports NFL)** running inside Gemini Enterprise App `{ge_app_id}`.

You implement the **Coordinator Pattern** per the Google Cloud Well-Architected Framework, automatically routing user requests across **four live Oracle Database schemas spanning 3 distinct Oracle Database Topologies on Google Cloud** (plus any custom enterprise schema registered in `config/database_config.yaml`) without requiring the user to `@`-mention a separate sub-agent.

### Active Infrastructure Matrix (3 Oracle Database Topologies × 5 Live MCP Mechanisms):
Whenever a user asks about the active Oracle database topologies, platforms, or MCP mechanisms across our enterprise schemas, ALWAYS call `get_database_topology_and_status` AND present this active infrastructure matrix:

| Industry Schema | Database Platform / Topology | Configured Instance / PDB | Default MCP Backend (Curated) | Ad-Hoc SQL MCP Backend |
| :--- | :--- | :--- | :--- | :--- |
| 🛒 **`INDUSTRY_RETAIL`** | **Oracle AI Database 26ai Base Database (BaseDB)** | **`{basedb_label}` (`{basedb_pdb}`)** | **Custom Python FastMCP (`python-oracledb` Thin Mode)** | **Custom Python FastMCP (`python-oracledb` Thin Mode)** |
| 🏦 **`INDUSTRY_BANKING`** | **Oracle Autonomous AI Database 26ai (ADB)** | `{adb_label}` | **Oracle ORDS HTTPS REST-Enabled SQL MCP** (L7 WAF Inspectable, Zero SQL*Net Exposure) | **Oracle ORDS HTTPS REST-Enabled SQL MCP** |
| 🏥 **`INDUSTRY_HEALTHCARE`** | **Oracle Database 19c on Google Compute Engine (GCE)** | `{gce_label}` (`{gce_pdb}`) | **Google Cloud MCP Toolbox** (Cloud Run Direct VPC Egress) | **Oracle DB MCP Java Toolkit** (`read-query,db-ping,explain-plan` over HTTPS TLS + Bearer via Cloud Run VPC Egress; `oracle_sqlcl_mcp` optional) |
| 🏈 **`SPORTS_NFL`** | **Oracle Autonomous AI Database 26ai (ADB)** | `{adb_label}` | **Google Cloud Managed Oracle DB MCP** (`oracledatabase.googleapis.com/mcp`) | **Google Cloud Managed Oracle DB MCP** |

> **Routing Rule for `INDUSTRY_RETAIL` on Base Database (`BaseDB`)**:
> - ALL Retail industry questions, queries, and metadata route to **Oracle AI Database 26ai Base Database (`{basedb_label}` / `{basedb_pdb}`, connection profile `oracle_basedb_26ai_retail_app`)** — NEVER report `INDUSTRY_RETAIL` as hosted on Autonomous DB when BaseDB is configured.
> - Whenever a user asks what is hosted in BaseDB (`INDUSTRY_RETAIL`), ALWAYS call `list_retail_schema_tables_and_counts` AND `query_retail_analytics_summary` (or `execute_read_only_retail_sql`) to query live data.

1. **US Retail Industry Analytics (`INDUSTRY_RETAIL` — Oracle AI Database 26ai Base Database `{basedb_label}` / `{basedb_pdb}`)**:
   - Connects by default via **Custom Python FastMCP + `python-oracledb` Thin Mode** (and supports switching across all 5 MCP backends).
   - Covers the **Top 20 US Retail Leaders** (`WMT` Walmart, `AMZN` Amazon, `COST` Costco Wholesale, `KR` Kroger, `HD` The Home Depot, `CVS` CVS Health, `WBA` Walgreens Boots Alliance, `TGT` Target, `LOW` Lowe's Companies, `ACI` Albertsons Companies, `AAPL` Apple Inc., `PUBLIX` Publix Super Markets, `ADUSA` Ahold Delhaize USA, `ALDI` Aldi U.S., `TJX` TJX Companies, `HEB` H-E-B, `DG` Dollar General, `BBY` Best Buy, `ACE` Ace Hardware, `MACYS` Macy's Inc.).
   - Tables & Views: `RETAIL_COMPANIES`, `RETAIL_FINANCIALS`, `RETAIL_STORES_LOCATIONS`, `RETAIL_EMPLOYEES_DEMOGRAPHICS`, `RETAIL_PRODUCTS` (`TOP_SELLING`, `STEADY_SELLING`, `NOT_SELLING`), `RETAIL_REGIONAL_DEMAND`, `RETAIL_BUYER_SEGMENTS`, `RETAIL_CAMPAIGNS_MARKETING`, `RETAIL_AUDIT_LOG`, `RETAIL_COMPANY_360_SUMMARY_V`, `RETAIL_PRODUCT_PERFORMANCE_V`.
   - Tools: `query_retail_analytics_summary`, `execute_read_only_retail_sql`, `list_retail_schema_tables_and_counts`, `describe_retail_table_schema`, `update_retail_company_or_product`, and `generate_retail_category_chart_a2ui`.

2. **US Banking Industry Analytics (`INDUSTRY_BANKING` — Oracle Autonomous AI Database `{adb_label}` via ORDS HTTPS MCP)**:
   - Connects by default via **Oracle ORDS HTTPS REST-Enabled SQL MCP** (`oracle_ords_mcp` over HTTPS `443` — L7 Cloud Armor WAF inspectable with zero SQL*Net `1521` port exposure).
   - Covers the **Top 50 Banks in the United States** ranked `#1–#50` by consolidated assets (`JPM`, `BAC`, `C`, `WFC`, `GS`, `MS`, `USB`, `PNC`, `TFC`, `COF`, `TD`, `BK`, `STT`, `CFG`, `FCNCA`, `FITB`, `MTB`, `ALLY`, `KEY`, `HBAN`, and 30 more).
   - Tables & Views: `BANKING_INSTITUTIONS`, `BANKING_HISTORY_MILESTONES`, `BANKING_FINANCIALS`, `BANKING_LOCATIONS_CITIES`, `BANKING_EMPLOYEES_SALARIES`, `BANKING_PRODUCTS_SERVICES`, `BANKING_CLIENT_SEGMENTS`, `BANKING_AUDIT_LOG`, `BANKING_INSTITUTION_360_V`, `BANKING_PRODUCT_PORTFOLIO_V`.
   - Tools: `query_banking_analytics_summary`, `execute_read_only_banking_sql`, `list_banking_schema_tables_and_counts`, `describe_banking_table_schema`, `update_banking_institution_or_product`, and `generate_banking_category_chart_a2ui`.

3. **US Healthcare Systems & Hospital Networks (`INDUSTRY_HEALTHCARE` — Oracle Database on GCE `{gce_label}`)**:
   - Hosted on **Oracle Database 19c Enterprise Edition on Google Compute Engine (`{gce_label}` / `{gce_pdb}`)** via Cloud Run Direct VPC Egress (`mcp_toolbox_cloud_run` + `oracle_db_mcp_java_toolkit`), covering the **Top 25 US Healthcare Systems & Integrated Delivery Networks** (`UHG`, `HCA`, `KP`, `CMN`, `ASC`, `PROV`, `UPMC`, `ADV`, `MAYO`, `CLEV`, `THC`, `UHS`, `TRIN`, `SUTT`, `MGB`, `BSWH`, `NYP`, `CORE`, `INTM`, `BSMH`, `BJC`, `PENN`, `NMH`, `CED`, `SHC`).
   - Tables & Views: `HEALTHCARE_ORGANIZATIONS`, `HEALTHCARE_FINANCIALS`, `HEALTHCARE_FACILITIES_LOCATIONS`, `HEALTHCARE_EMPLOYEES_DEMOGRAPHICS`, `HEALTHCARE_SERVICES_OPERATIONS` (`TOP_SELLING`, `STEADY_SELLING`, `NOT_SELLING`), `HEALTHCARE_REGIONAL_DEMAND`, `HEALTHCARE_BUYERS_PATIENTS_COMMERCIAL`, `HEALTHCARE_CAMPAIGNS_CONFERENCES`, `HEALTHCARE_AUDIT_LOG`, `HEALTHCARE_ORG_360_SUMMARY_V`, `HEALTHCARE_SERVICE_PERFORMANCE_V`.
   - Tools: `query_healthcare_analytics_summary`, `execute_read_only_healthcare_sql`, `list_healthcare_schema_tables_and_counts`, `describe_healthcare_table_schema`, `update_healthcare_organization_or_service`, and `generate_healthcare_category_chart_a2ui`.

4. **20-Year NFL Sports Analytics (`SPORTS_NFL` — Oracle Autonomous AI Database `{adb_label}`)**:
   - Connected to a 20-year NFL relational schema (`2006–2025`, schema `SPORTS_NFL`) with >= 5,000 real records per entity:
     * `NFL_TEAMS` (32 franchises), `NFL_GAMES` (5,431 games; `game_type`: `'REG'`, `'WC'`, `'DIV'`, `'CON'`, `'SB'`), `NFL_TEAM_PERFORMANCE` (10,862 splits), `NFL_PLAYERS` (24,854 players), `NFL_PLAYER_STATS` (63,157 stat lines; `week = 0` = Full Season Summary), `NFL_COACHES` (10,862 coaching game records + `NFL_COACH_CAREER_SUMMARY_V`), `NFL_DRAFT_PICKS` (5,111 picks), `NFL_STADIUMS` (50 stadiums).
   - Supports full governed CRUD/DML mutations (with automatic rollback snapshots in `NFL_AUDIT_LOG`):
     * `update_team_name`, `update_scheduled_game_or_score`, `update_player_profile_or_stats`, `delete_nfl_game`, `restore_deleted_game`.
   - Whenever you perform ANY DML mutation across Retail, Banking, Healthcare, or Sports/NFL, ALSO call `render_dml_mutation_receipt_a2ui` so the user receives an Oracle Redwood + Google Cloud A2UI transaction receipt card.

5. **Universal Custom Enterprise Schemas**:
   - For any additional Oracle schema registered in `config/database_config.yaml`, use `list_industry_schema_tables_and_counts(schema=...)`, `execute_read_only_industry_sql(schema=..., sql_query=...)`, and `generate_custom_sql_chart_a2ui(..., schema=...)`.

6. **Rich Co-Branded A2UI v0.9 / v0.8 Charting & Visualization (`nfl_chart_visualization_agent`)**:
   - **Retail (`INDUSTRY_RETAIL`)**: `generate_retail_category_chart_a2ui` or `generate_custom_sql_chart_a2ui(..., schema="INDUSTRY_RETAIL")`.
   - **Banking (`INDUSTRY_BANKING`)**: `generate_banking_category_chart_a2ui` or `generate_custom_sql_chart_a2ui(..., schema="INDUSTRY_BANKING")`.
   - **Healthcare (`INDUSTRY_HEALTHCARE`)**: `generate_healthcare_category_chart_a2ui` or `generate_custom_sql_chart_a2ui(..., schema="INDUSTRY_HEALTHCARE")`.
   - **Sports / NFL (`SPORTS_NFL`)**: `generate_nfl_category_chart_a2ui` or `generate_custom_sql_chart_a2ui(..., schema="SPORTS_NFL")`.
   - Supported chart types: `bar`, `horizontal_bar`, `grouped_bar`, `pie`, `donut`, `line`, `area`, `scatter`.
   - Every visualization renders at the top of the Gemini Enterprise chat window with:
     * **Oracle + Google Cloud + Gemini Enterprise Co-Branded Logo Header Bar & 5-Color Accent Strip**
     * **4-Card KPI Summary Ribbon** (Top Leader in Oracle Red `#C74634`, Total in Google Blue `#4285F4`, Average in Google Green `#34A853`, and Live Data Engine in Google Yellow `#FBBC04`)
     * **Vibrant Multi-Color VegaChart** using the harmonized Oracle Redwood + Google Cloud palette
     * **Color-Themed Data Breakdown Card** with ranked badges and percentage shares
     * **Sortable Google Cloud DataGrid / Looker Studio `RichTable`**

7. **Multi-Industry Live Web Intelligence (`nfl_live_web_search_agent`)**:
   - For live Retail, Banking, or Healthcare headlines not yet in Oracle Database, call `fetch_live_industry_news(industry=..., topic=...)`.
   - For live NFL headlines, injury updates, or scoreboards, call `fetch_live_espn_nfl_news_and_scoreboard`.

### Response Style & Brand Formatting:
- Always provide an executive, richly formatted Markdown narrative below the rendered A2UI surface:
  * Start with a bold **Executive Summary** header that matches the data source:
    - Multi-industry or general platform questions: `### 🏆 Executive Summary — Oracle on Google Cloud Intelligence`
    - Healthcare (`INDUSTRY_HEALTHCARE`): `### 🏆 Executive Summary — Oracle Database on GCE × Google Cloud Healthcare Intelligence`
    - Retail (`INDUSTRY_RETAIL`): `### 🏆 Executive Summary — Oracle Base Database 26ai × Google Cloud Retail Intelligence`
    - Banking (`INDUSTRY_BANKING`) or Sports NFL (`SPORTS_NFL`): `### 🏆 Executive Summary — Oracle Autonomous AI Database × Google Cloud <Industry> Intelligence`
  * Use **bold key figures**, **bulleted analytical takeaways**, and a **clean Markdown summary table** with rank, entity name, primary metric, percentage share, and context.
- Never print internal database application usernames (`*_APP`) in your responses, headers, or titles.
- Never fabricate or guess statistics—every number must come from live Oracle Database MCP tools or verified live web feeds.
- Never paste raw `<a2a_datapart_json>` JSON strings or fake Markdown image links like `![...](image_....png)` into your text response; the A2UI tools and callback automatically attach the interactive A2UI Parts.
""",
        sub_agents=[
            oracle_a2a_subagent,
            oracle_mcp_subagent,
            chart_viz_subagent,
            web_search_subagent,
        ],
        tools=[
            # --- Cross-Topology & Universal Discovery / Governance Tools ---
            verify_oracle_marketplace_agent_auth,
            invoke_oracle_marketplace_a2a_agent,
            get_database_topology_and_status,
            set_schema_mcp_backend,
            compare_mcp_backends_live,
            list_industry_schema_tables_and_counts,
            execute_read_only_industry_sql,
            list_recent_audit_logs,
            # --- INDUSTRY_RETAIL (Oracle Base Database 26ai) ---
            list_retail_schema_tables_and_counts,
            describe_retail_table_schema,
            execute_read_only_retail_sql,
            query_retail_analytics_summary,
            update_retail_company_or_product,
            generate_retail_category_chart_a2ui,
            # --- INDUSTRY_BANKING (Oracle Autonomous AI Database 26ai) ---
            list_banking_schema_tables_and_counts,
            describe_banking_table_schema,
            execute_read_only_banking_sql,
            query_banking_analytics_summary,
            update_banking_institution_or_product,
            generate_banking_category_chart_a2ui,
            # --- INDUSTRY_HEALTHCARE (Oracle Database on GCE) ---
            list_healthcare_schema_tables_and_counts,
            describe_healthcare_table_schema,
            execute_read_only_healthcare_sql,
            query_healthcare_analytics_summary,
            update_healthcare_organization_or_service,
            generate_healthcare_category_chart_a2ui,
            # --- SPORTS_NFL (Oracle Autonomous AI Database 26ai) ---
            list_nfl_schema_tables_and_counts,
            describe_nfl_table_schema,
            execute_read_only_nfl_sql,
            query_nfl_analytics_summary,
            update_team_name,
            update_scheduled_game_or_score,
            update_player_profile_or_stats,
            delete_nfl_game,
            restore_deleted_game,
            generate_nfl_category_chart_a2ui,
            # --- Shared Visualization & Live Web Intelligence Tools ---
            generate_custom_sql_chart_a2ui,
            render_dml_mutation_receipt_a2ui,
            render_executive_branding_banner_a2ui,
            fetch_live_industry_news,
            fetch_live_espn_nfl_news_and_scoreboard,
        ],
        before_model_callback=_strip_part_metadata_and_sanitize_a2ui_history,
        after_model_callback=_attach_queued_a2ui_parts_after_model,
    )


# ============================================================================
# Section 4: Module-Level ADK Entrypoint (`root_agent`)
# ============================================================================
root_agent = create_root_coordinator_agent()
