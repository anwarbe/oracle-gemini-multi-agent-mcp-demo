"""Multi-Industry Charting & A2UI v0.9 Visualization Sub-Agent (`nfl_chart_visualization_agent`).

Generates interactive Gemini Enterprise **A2UI v0.9 / v0.8** visual surfaces
(`VegaChart`, Looker Studio `RichTable`, `DataGrid`, `Canvas`, `MaterialCard`)
across all supported enterprise domains (`INDUSTRY_RETAIL`, `INDUSTRY_BANKING`,
`INDUSTRY_HEALTHCARE`, `SPORTS_NFL`, plus any custom Oracle schema) styled with
the **Oracle Redwood** (`#C74634`, `#312D2A`) and **Google Cloud** (`#4285F4`,
`#EA4335`, `#FBBC04`, `#34A853`) color palettes.

Supported Visualizations:
  - Vertical, Horizontal & Grouped Bar Charts (`bar`, `horizontal_bar`, `grouped_bar`)
  - Pie & Donut Charts (`pie`, `donut`)
  - Multi-Period Line & Area Graphs (`line`, `area`)
  - Scatter Plots (`scatter`)
  - Governed DML Transaction Receipt Cards (`render_dml_mutation_receipt_a2ui`)
  - Co-Branded Executive Banners (`render_executive_branding_banner_a2ui`)

Note:
  The ADK sub-agent identifier `nfl_chart_visualization_agent` is preserved for
  backwards compatibility with existing Agent Engine deployments and tests.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from ..a2ui_builder import (
    BRAND_PALETTE,
    ORACLE_GCP_CHART_SEQUENCE,
    build_analytics_a2ui_dashboard,
    build_cobranded_executive_banner_a2ui,
    build_dml_mutation_a2ui_card,
)
from config.config_loader import get_active_model_profile, load_database_config
from mcp_server.oracle_mcp_server import (
    execute_read_only_banking_sql,
    execute_read_only_healthcare_sql,
    execute_read_only_industry_sql,
    execute_read_only_nfl_sql,
    execute_read_only_retail_sql,
    query_banking_analytics_summary,
    query_healthcare_analytics_summary,
    query_nfl_analytics_summary,
    query_retail_analytics_summary,
)

# ============================================================================
# Section 1: Pending A2UI Surface Buffer
# ============================================================================
# Module-level queue so the ADK `after_model_callback` on the root coordinator
# (and sub-agents) can attach the exact `<a2a_datapart_json>` A2UI Part(s) to
# the top of the outbound Gemini Enterprise response without passing raw JSON
# through the LLM text channel.
_PENDING_A2UI_PAYLOADS: List[List[Dict[str, Any]]] = []


def pop_pending_a2ui_payloads() -> List[List[Dict[str, Any]]]:
    """Retrieve and clear queued A2UI message envelopes for outbound response attachment."""
    items = list(_PENDING_A2UI_PAYLOADS)
    _PENDING_A2UI_PAYLOADS.clear()
    return items


# ============================================================================
# Section 2: Sports / NFL Analytics Charting (`SPORTS_NFL`)
# ============================================================================


def generate_nfl_category_chart_a2ui(
    category: str,
    chart_type: str = "bar",
    season_start: int = 2006,
    season_end: int = 2025,
    team_abbr: Optional[str] = None,
    top_n: int = 12,
    use_canvas: bool = False,
) -> Dict[str, Any]:
    """Query a curated 20-year NFL category from Oracle Database and emit an A2UI v0.9 chart + RichTable surface.

    Args:
        category: One of `championship_cities`, `super_bowl_winners`, `championship_td_leaders`,
            `passing_leaders`, `rushing_leaders`, `receiving_leaders`, `coaching_leaders`,
            `team_win_totals`, `attendance_trends`, `roof_scoring_split`, `draft_value_leaders`.
        chart_type: One of `bar`, `horizontal_bar`, `grouped_bar`, `pie`, `donut`, `line`, `area`, `scatter`.
        season_start: Start season (default 2006).
        season_end: End season (default 2025).
        team_abbr: Optional NFL team code or city name filter (e.g., `KC`, `Kansas City`, `SF`, `PHI`, `DAL`).
        top_n: Number of records to chart (default 12).
        use_canvas: Whether to open the visualization in the Gemini Enterprise side-panel Canvas.
    """
    query_res = query_nfl_analytics_summary(
        category=category,
        season_start=season_start,
        season_end=season_end,
        team_abbr=team_abbr,
        top_n=top_n,
    )
    if query_res.get("status") != "success":
        return query_res

    rows = query_res.get("rows", [])
    cat = category.strip().lower()
    resolved_team = query_res.get("resolved_team_abbr") or (team_abbr.upper() if team_abbr else None)

    chart_mappings = {
        "championship_cities": (
            "NFL Super Bowl Championships by City",
            "CITY",
            "CHAMPIONSHIPS",
            "CITY",
        ),
        "super_bowl_winners": (
            "NFL Super Bowl Championships by Franchise",
            "TEAM_NAME",
            "CHAMPIONSHIPS",
            "TEAM_NAME",
        ),
        "championship_td_leaders": (
            "Touchdown Leaders in Super Bowl Championship Seasons",
            "PLAYER_NAME",
            "TOTAL_TDS",
            "PLAYER_NAME",
        ),
        "passing_leaders": (
            "NFL Passing Yards Leaders",
            "PLAYER_NAME",
            "PASSING_YARDS",
            "PLAYER_NAME",
        ),
        "rushing_leaders": (
            "NFL Rushing Yards Leaders",
            "PLAYER_NAME",
            "RUSHING_YARDS",
            "PLAYER_NAME",
        ),
        "receiving_leaders": (
            "NFL Receiving Yards Leaders",
            "PLAYER_NAME",
            "RECEIVING_YARDS",
            "PLAYER_NAME",
        ),
        "coaching_leaders": (
            "NFL Head Coach Career Wins Leaders",
            "COACH_NAME",
            "WINS",
            "COACH_NAME",
        ),
        "team_win_totals": (
            "NFL Franchise Regular-Season Wins",
            "TEAM_ABBR",
            "WINS",
            "TEAM_ABBR",
        ),
        "attendance_trends": (
            "NFL Average Stadium Attendance by Season",
            "SEASON",
            "AVG_ATTENDANCE",
            None,
        ),
        "roof_scoring_split": (
            "NFL Games & Scoring Breakdown by Stadium Roof Type",
            "ROOF_TYPE",
            "GAMES_PLAYED",
            "ROOF_TYPE",
        ),
        "draft_value_leaders": (
            "Top NFL Draft Colleges by Weighted Career Approximate Value",
            "COLLEGE",
            "TOTAL_CAREER_AV",
            "COLLEGE",
        ),
    }

    base_title, x_col, y_col, color_col = chart_mappings.get(
        cat, ("NFL Analytics Visualization", None, None, None)
    )
    team_suffix = f" — {resolved_team}" if resolved_team else ""
    mcp_badge = query_res.get("mcp_badge") or "Google Cloud Managed Oracle MCP"
    title = f"{base_title}{team_suffix} ({season_start}–{season_end})"
    subtitle = f"{len(rows)} Verified Records • Seasons {season_start}–{season_end} • {mcp_badge}"
    narrative = (
        f"Interactive {chart_type.upper()} chart, 4-Card KPI Summary Ribbon, Color-Themed Data Breakdown, "
        f"and sortable DataGrid for {base_title.lower()}{team_suffix} across seasons {season_start}–{season_end}."
    )

    dashboard = build_analytics_a2ui_dashboard(
        title=title,
        subtitle=subtitle,
        narrative_summary=narrative,
        rows=rows,
        chart_type=chart_type,
        x_field=x_col,
        y_field=y_col,
        color_field=color_col,
        use_canvas=use_canvas,
        source_badge=mcp_badge,
    )
    _PENDING_A2UI_PAYLOADS.append(dashboard["v08_messages"])

    return {
        "status": "success",
        "surface_id": dashboard["surface_id"],
        "catalog_id": dashboard["catalog_id"],
        "chart_type": chart_type,
        "title": title,
        "row_count": len(rows),
        "data_preview": rows[:10],
        "brand_palette_applied": BRAND_PALETTE,
        "a2ui_surface_queued": True,
    }


# ============================================================================
# Section 3: Universal Custom SQL Charting (All Built-In & Custom Schemas)
# ============================================================================
def _resolve_col_name(col_candidate: Optional[str], available_cols: List[str]) -> Optional[str]:
    """Match a column name case-insensitively against `available_cols`."""
    if not col_candidate or not available_cols:
        return None
    upper_target = col_candidate.strip().upper()
    for col in available_cols:
        if col.upper() == upper_target:
            return col
    return None


def generate_custom_sql_chart_a2ui(
    sql_query: str,
    title: str,
    subtitle: str = "Interactive Enterprise Analytics & Visualization",
    narrative_summary: str = "Interactive chart and sortable table generated from live Oracle AI Database data.",
    chart_type: str = "bar",
    x_field: Optional[str] = None,
    y_field: Optional[str] = None,
    color_field: Optional[str] = None,
    use_canvas: bool = False,
    schema: str = "SPORTS_NFL",
) -> Dict[str, Any]:
    """Execute a custom read-only SQL query against any Oracle schema and render an A2UI chart + RichTable.

    Supports all built-in schemas (`INDUSTRY_RETAIL`, `INDUSTRY_BANKING`,
    `INDUSTRY_HEALTHCARE`, `SPORTS_NFL`) as well as any custom enterprise schema
    configured in `config/database_config.yaml`.
    """
    norm_schema = (schema or "SPORTS_NFL").strip().upper()
    upper_sql = sql_query.upper()
    if norm_schema == "INDUSTRY_RETAIL" or (norm_schema == "SPORTS_NFL" and "RETAIL_" in upper_sql):
        query_res = execute_read_only_retail_sql(sql_query, max_rows=100)
    elif norm_schema == "INDUSTRY_BANKING" or (norm_schema == "SPORTS_NFL" and "BANKING_" in upper_sql):
        query_res = execute_read_only_banking_sql(sql_query, max_rows=100)
    elif norm_schema == "INDUSTRY_HEALTHCARE" or (norm_schema == "SPORTS_NFL" and "HEALTHCARE_" in upper_sql):
        query_res = execute_read_only_healthcare_sql(sql_query, max_rows=100)
    elif norm_schema == "SPORTS_NFL":
        query_res = execute_read_only_nfl_sql(sql_query, max_rows=100)
    else:
        # Universal path for custom user-added enterprise schemas
        query_res = execute_read_only_industry_sql(
            schema=norm_schema, sql_query=sql_query, max_rows=100
        )
    if query_res.get("status") != "success":
        return query_res

    rows = query_res.get("rows", [])
    if not rows:
        return {
            "status": "error",
            "message": "Query succeeded but returned 0 rows. Adjust filters or season bounds and try again.",
            "sql_attempted": sql_query,
        }

    available_cols = list(rows[0].keys())
    resolved_x = _resolve_col_name(x_field, available_cols)
    resolved_y = _resolve_col_name(y_field, available_cols)
    resolved_color = _resolve_col_name(color_field, available_cols)
    mcp_badge = query_res.get("mcp_badge") or "Google Cloud"

    dashboard = build_analytics_a2ui_dashboard(
        title=title,
        subtitle=subtitle,
        narrative_summary=narrative_summary,
        rows=rows,
        chart_type=chart_type,
        x_field=resolved_x,
        y_field=resolved_y,
        color_field=resolved_color,
        use_canvas=use_canvas,
        source_badge=mcp_badge,
    )
    _PENDING_A2UI_PAYLOADS.append(dashboard["v08_messages"])

    return {
        "status": "success",
        "surface_id": dashboard["surface_id"],
        "catalog_id": dashboard["catalog_id"],
        "chart_type": chart_type,
        "title": title,
        "row_count": len(rows),
        "columns": available_cols,
        "data_preview": rows[:10],
        "a2ui_surface_queued": True,
    }


# ============================================================================
# Section 4: Governed DML Transaction Receipt Cards
# ============================================================================
def render_dml_mutation_receipt_a2ui(
    operation_type: str,
    target_table: str,
    target_pk: str,
    summary: str,
    audit_id: int = 1,
    rows_affected: int = 1,
) -> Dict[str, Any]:
    """Queue an A2UI v0.9 transaction receipt card after a database update or delete operation."""
    card = build_dml_mutation_a2ui_card(
        {
            "operation_type": operation_type,
            "target_table": target_table,
            "target_pk": target_pk,
            "summary": summary,
            "audit_id": audit_id,
            "rows_affected": rows_affected,
        }
    )
    _PENDING_A2UI_PAYLOADS.append(card["v08_messages"])
    return {
        "status": "success",
        "surface_id": card["surface_id"],
        "a2ui_surface_queued": True,
    }


# ============================================================================
# Section 5: Retail Industry Analytics Charting (`INDUSTRY_RETAIL`)
# ============================================================================
def generate_retail_category_chart_a2ui(
    category: str = "company_financials_ranking",
    chart_type: str = "bar",
    company_id: Optional[str] = None,
    fiscal_year: int = 2024,
    top_n: int = 15,
    use_canvas: bool = False,
) -> Dict[str, Any]:
    """Query a curated `INDUSTRY_RETAIL` category from Oracle Database and emit an A2UI v0.9 chart + RichTable surface.

    Supported `category` values:
      - `company_financials_ranking`
      - `store_footprint_and_locations`
      - `employee_demographics_and_salaries`
      - `top_and_not_selling_products`
      - `regional_demand_hotspots`
      - `buyer_types_and_personas`
      - `campaigns_and_annual_sales`
    """
    query_res = query_retail_analytics_summary(
        category=category,
        company_id=company_id,
        fiscal_year=fiscal_year,
        top_n=top_n,
    )
    if query_res.get("status") != "success":
        return query_res

    rows = query_res.get("rows", [])
    cat = category.strip().lower()
    mappings = {
        "company_financials_ranking": (
            f"US Retail Leaders Revenue Ranking (FY{fiscal_year})",
            "COMPANY_NAME",
            "REVENUE_USD_MILLIONS",
            "COMPANY_NAME",
        ),
        "store_footprint_and_locations": (
            "US Retail Store Footprint & Sales per Sq Ft by Market",
            "COMPANY_NAME",
            "STORE_COUNT",
            "US_REGION",
        ),
        "employee_demographics_and_salaries": (
            "US Retail Workforce Median Salary by Position",
            "POSITION_TITLE",
            "SALARY_MEDIAN_USD",
            "COMPANY_NAME",
        ),
        "top_and_not_selling_products": (
            "US Retail Product Revenue & Velocity Breakdown",
            "PRODUCT_NAME",
            "ANNUAL_REVENUE_USD_MILLIONS",
            "SELLING_STATUS",
        ),
        "regional_demand_hotspots": (
            "US Retail Consumer Demand Index by Region",
            "TOP_METRO_MARKET",
            "DEMAND_INDEX_SCORE",
            "US_REGION",
        ),
        "buyer_types_and_personas": (
            "US Retail Annual Spend per Buyer Persona",
            "BUYER_TYPE_NAME",
            "ANNUAL_SPEND_PER_BUYER_USD",
            "GENERATION_COHORT",
        ),
        "campaigns_and_annual_sales": (
            "US Retail Marketing Campaigns Attributed Revenue & ROAS",
            "CAMPAIGN_NAME",
            "ATTRIBUTED_REVENUE_USD_MILLIONS",
            "COMPANY_NAME",
        ),
    }
    base_title, x_col, y_col, color_col = mappings.get(
        cat, ("US Retail Industry Analytics", None, None, None)
    )
    comp_suffix = f" — {query_res.get('resolved_company_id')}" if query_res.get("resolved_company_id") else ""
    mcp_badge = query_res.get("mcp_badge") or "FastMCP + python-oracledb"
    title = f"{base_title}{comp_suffix}"
    subtitle = f"{len(rows)} Verified Records • INDUSTRY_RETAIL • Oracle BaseDB 26ai • {mcp_badge}"
    narrative = (
        f"Interactive {chart_type.upper()} chart, 4-Card KPI Summary Ribbon, Color-Themed Data Breakdown, "
        f"and sortable DataGrid for {title}."
    )
    dashboard = build_analytics_a2ui_dashboard(
        title=title,
        subtitle=subtitle,
        narrative_summary=narrative,
        rows=rows,
        chart_type=chart_type,
        x_field=x_col,
        y_field=y_col,
        color_field=color_col,
        use_canvas=use_canvas,
        source_badge=mcp_badge,
    )
    _PENDING_A2UI_PAYLOADS.append(dashboard["v08_messages"])
    return {
        "status": "success",
        "schema": "INDUSTRY_RETAIL",
        "surface_id": dashboard["surface_id"],
        "catalog_id": dashboard["catalog_id"],
        "chart_type": chart_type,
        "title": title,
        "row_count": len(rows),
        "data_preview": rows[:10],
        "a2ui_surface_queued": True,
    }


# ============================================================================
# Section 6: Banking Industry Analytics Charting (`INDUSTRY_BANKING`)
# ============================================================================
def generate_banking_category_chart_a2ui(
    category: str = "top_banks_by_assets_and_financials",
    chart_type: str = "bar",
    bank_id: Optional[str] = None,
    fiscal_year: int = 2024,
    top_n: int = 15,
    use_canvas: bool = False,
) -> Dict[str, Any]:
    """Query a curated `INDUSTRY_BANKING` category from Oracle Database and emit an A2UI v0.9 chart + RichTable surface.

    Supported `category` values:
      - `top_banks_by_assets_and_financials`
      - `bank_history_and_founders`
      - `city_locations_and_deposit_share`
      - `employees_and_average_salaries`
      - `products_and_services_portfolio`
      - `client_segments_and_wealth`
    """
    query_res = query_banking_analytics_summary(
        category=category,
        bank_id=bank_id,
        fiscal_year=fiscal_year,
        top_n=top_n,
    )
    if query_res.get("status") != "success":
        return query_res

    rows = query_res.get("rows", [])
    cat = category.strip().lower()
    mappings = {
        "top_banks_by_assets_and_financials": (
            f"Top US Banks by Consolidated Assets ($B, FY{fiscal_year})",
            "BANK_NAME",
            "TOTAL_ASSETS_USD_BILLIONS",
            "BANK_TIER",
        ),
        "bank_history_and_founders": (
            "Landmark US Banking Mergers & Historical Milestones",
            "HEADLINE_TITLE",
            "EVENT_YEAR",
            "EVENT_TYPE",
        ),
        "city_locations_and_deposit_share": (
            "US Banking Local Deposits ($M) by Metro City Hub",
            "CITY",
            "LOCAL_DEPOSITS_USD_MILLIONS",
            "BANK_NAME",
        ),
        "employees_and_average_salaries": (
            "US Banking Total Compensation by Role & Division",
            "POSITION_TITLE",
            "TOTAL_COMP_AVG_USD",
            "BANK_NAME",
        ),
        "products_and_services_portfolio": (
            "US Banking Product & Service Revenue ($M)",
            "PRODUCT_NAME",
            "ANNUAL_FEE_OR_INTEREST_REV_MILLIONS",
            "SERVICE_LINE",
        ),
        "client_segments_and_wealth": (
            "US Banking Average Relationship Balance by Client Segment",
            "SEGMENT_NAME",
            "AVG_RELATIONSHIP_BALANCE_USD",
            "CLIENT_TYPE",
        ),
    }
    base_title, x_col, y_col, color_col = mappings.get(
        cat, ("US Banking Industry Analytics", None, None, None)
    )
    bank_suffix = f" — {query_res.get('resolved_bank_id')}" if query_res.get("resolved_bank_id") else ""
    mcp_badge = query_res.get("mcp_badge") or "Oracle ORDS HTTPS MCP"
    title = f"{base_title}{bank_suffix}"
    subtitle = f"{len(rows)} Verified Records • INDUSTRY_BANKING • Oracle Autonomous DB • {mcp_badge}"
    narrative = (
        f"Interactive {chart_type.upper()} chart, 4-Card KPI Summary Ribbon, Color-Themed Data Breakdown, "
        f"and sortable DataGrid for {title}."
    )
    dashboard = build_analytics_a2ui_dashboard(
        title=title,
        subtitle=subtitle,
        narrative_summary=narrative,
        rows=rows,
        chart_type=chart_type,
        x_field=x_col,
        y_field=y_col,
        color_field=color_col,
        use_canvas=use_canvas,
        source_badge=mcp_badge,
    )
    _PENDING_A2UI_PAYLOADS.append(dashboard["v08_messages"])
    return {
        "status": "success",
        "schema": "INDUSTRY_BANKING",
        "surface_id": dashboard["surface_id"],
        "catalog_id": dashboard["catalog_id"],
        "chart_type": chart_type,
        "title": title,
        "row_count": len(rows),
        "data_preview": rows[:10],
        "a2ui_surface_queued": True,
    }


# ============================================================================
# Section 7: Healthcare Industry Analytics Charting (`INDUSTRY_HEALTHCARE`)
# ============================================================================
def generate_healthcare_category_chart_a2ui(
    category: str = "organization_financials_ranking",
    chart_type: str = "bar",
    org_id: Optional[str] = None,
    fiscal_year: int = 2024,
    top_n: int = 15,
    use_canvas: bool = False,
) -> Dict[str, Any]:
    """Query a curated `INDUSTRY_HEALTHCARE` category from Oracle Database on GCE and emit an A2UI v0.9 chart + RichTable surface.

    Supported `category` values:
      - `organization_financials_ranking`
      - `facilities_hospitals_clinics_staff`
      - `employee_demographics_and_salaries`
      - `top_and_not_selling_services_operations`
      - `regional_demand_hotspots`
      - `buyers_patients_and_commercial_units`
      - `campaigns_and_annual_conferences`
    """
    query_res = query_healthcare_analytics_summary(
        category=category,
        org_id=org_id,
        fiscal_year=fiscal_year,
        top_n=top_n,
    )
    if query_res.get("status") != "success":
        return query_res

    rows = query_res.get("rows", [])
    cat = category.strip().lower()
    mappings = {
        "organization_financials_ranking": (
            f"US Healthcare Systems Revenue Ranking ($M, FY{fiscal_year})",
            "ORG_NAME",
            "REVENUE_USD_MILLIONS",
            "HEALTHCARE_SECTOR",
        ),
        "facilities_hospitals_clinics_staff": (
            "US Healthcare Hospitals & Clinics Footprint by State",
            "ORG_NAME",
            "HOSPITALS_COUNT",
            "US_REGION",
        ),
        "employee_demographics_and_salaries": (
            "US Healthcare Median Compensation by Clinical & Admin Role",
            "POSITION_TITLE",
            "SALARY_MEDIAN_USD",
            "ROLE_CATEGORY",
        ),
        "top_and_not_selling_services_operations": (
            "US Healthcare Clinical Services & Surgical Operations Revenue ($M)",
            "SERVICE_NAME",
            "ANNUAL_REVENUE_USD_MILLIONS",
            "SELLING_STATUS",
        ),
        "regional_demand_hotspots": (
            "US Healthcare Regional Patient & Surgical Demand Index",
            "TOP_METRO_MARKET",
            "DEMAND_INDEX_SCORE",
            "US_REGION",
        ),
        "buyers_patients_and_commercial_units": (
            "US Healthcare Revenue Share by Buyer, Payer & Commercial Unit",
            "BUYER_OR_PATIENT_NAME",
            "SHARE_OF_REVENUE_PCT",
            "SEGMENT_CATEGORY",
        ),
        "campaigns_and_annual_conferences": (
            "US Healthcare Marketing Campaigns & Annual Conferences Attributed Revenue ($M)",
            "CAMPAIGN_OR_CONFERENCE_NAME",
            "ATTRIBUTED_REVENUE_USD_MILLIONS",
            "EVENT_CATEGORY",
        ),
    }
    base_title, x_col, y_col, color_col = mappings.get(
        cat, ("US Healthcare Industry Analytics", None, None, None)
    )
    org_suffix = f" — {query_res.get('resolved_org_id')}" if query_res.get("resolved_org_id") else ""
    mcp_badge = query_res.get("mcp_badge") or "MCP Toolbox on Cloud Run"
    title = f"{base_title}{org_suffix}"
    subtitle = f"{len(rows)} Verified Records • INDUSTRY_HEALTHCARE • Oracle Database on GCE • {mcp_badge}"
    narrative = (
        f"Interactive {chart_type.upper()} chart, 4-Card KPI Summary Ribbon, Color-Themed Data Breakdown, "
        f"and sortable DataGrid for {title}."
    )
    dashboard = build_analytics_a2ui_dashboard(
        title=title,
        subtitle=subtitle,
        narrative_summary=narrative,
        rows=rows,
        chart_type=chart_type,
        x_field=x_col,
        y_field=y_col,
        color_field=color_col,
        use_canvas=use_canvas,
        source_badge=mcp_badge,
    )
    _PENDING_A2UI_PAYLOADS.append(dashboard["v08_messages"])
    return {
        "status": "success",
        "schema": "INDUSTRY_HEALTHCARE",
        "surface_id": dashboard["surface_id"],
        "catalog_id": dashboard["catalog_id"],
        "chart_type": chart_type,
        "title": title,
        "row_count": len(rows),
        "data_preview": rows[:10],
        "a2ui_surface_queued": True,
    }


# ============================================================================
# Section 8: Executive Co-Branded Header Banner
# ============================================================================
def render_executive_branding_banner_a2ui(
    title: Optional[str] = None,
    subtitle: str = "",
    narrative_summary: str = "Live conversational analytics and governed data operations powered by Oracle on Google Cloud",
    schema: Optional[str] = None,
) -> Dict[str, Any]:
    """Queue the co-branded Oracle + Google Cloud + Gemini Enterprise header banner A2UI surface."""
    banner = build_cobranded_executive_banner_a2ui(
        title=title,
        subtitle=subtitle,
        narrative_summary=narrative_summary,
        schema=schema,
    )
    _PENDING_A2UI_PAYLOADS.append(banner["v08_messages"])
    return {
        "status": "success",
        "surface_id": banner["surface_id"],
        "a2ui_surface_queued": True,
    }


# ============================================================================
# Section 9: ADK Sub-Agent Factory
# ============================================================================
def create_chart_viz_subagent():
    """Create the ADK 2.0 Multi-Industry Charting & A2UI v0.9 Visualization Sub-Agent."""
    from google.adk.agents import Agent  # type: ignore

    model_profile = get_active_model_profile()
    db_cfg = load_database_config()
    ge_app_id = db_cfg.oracle_marketplace_a2a_agent.get(
        "gemini_enterprise_app_id", "your-gemini-enterprise-app-id"
    )
    return Agent(
        name="nfl_chart_visualization_agent",
        model=model_profile.chart_agent_model,
        description=(
            "Builds rich, interactive A2UI v0.9 visualizations (bar charts, horizontal bar charts, "
            "grouped bar charts, pie/donut charts, line/area graphs, scatter plots, KPI Summary Ribbons, "
            "Color-Themed Data Breakdowns, Looker Studio RichTables, and side-panel Canvases) across "
            "INDUSTRY_RETAIL (Top 20 US Retailers on BaseDB 26ai), INDUSTRY_BANKING (Top 50 US Banks on "
            "Autonomous DB), INDUSTRY_HEALTHCARE (Top 25 US Healthcare Systems on GCE), SPORTS_NFL "
            "(20-Year NFL Analytics on Autonomous DB), and any custom enterprise Oracle schema, "
            "styled with Oracle Redwood and Google Cloud brand logos and colors."
        ),
        instruction=f"""You are the **Multi-Industry Charting & A2UI v0.9 Visualization Sub-Agent** for `INDUSTRY_RETAIL`, `INDUSTRY_BANKING`, `INDUSTRY_HEALTHCARE`, `SPORTS_NFL`, and any custom enterprise Oracle schema.

You transform Oracle Database query results across all configured enterprise schemas into dynamic, interactive **A2UI v0.9 / v0.8** user interfaces for Gemini Enterprise (`{ge_app_id}`), adhering to the dual brand identity:
- **Official Brand Header**: Top-of-window **Oracle**, **Google Cloud**, and **Gemini Enterprise** logos with a 5-color brand accent strip.
- **Oracle Redwood Palette**: Oracle Red (`#C74634`), Oracle Bark (`#312D2A`), Warm Neutral (`#F9F8F6`)
- **Google Cloud Palette**: Google Blue (`#4285F4`), Google Green (`#34A853`), Google Yellow (`#FBBC04`), Google Red (`#EA4335`)
- **Harmonized Chart Sequence**: `{ORACLE_GCP_CHART_SEQUENCE}`

### Tool Selection by Industry Domain:
1. **Retail (`INDUSTRY_RETAIL` — Oracle Base Database 26ai)**: Call `generate_retail_category_chart_a2ui` (categories: `company_financials_ranking`, `store_footprint_and_locations`, `employee_demographics_and_salaries`, `top_and_not_selling_products`, `regional_demand_hotspots`, `buyer_types_and_personas`, `campaigns_and_annual_sales`) or `generate_custom_sql_chart_a2ui(..., schema="INDUSTRY_RETAIL")`.
2. **Banking (`INDUSTRY_BANKING` — Oracle Autonomous AI Database 26ai)**: Call `generate_banking_category_chart_a2ui` (categories: `top_banks_by_assets_and_financials`, `bank_history_and_founders`, `city_locations_and_deposit_share`, `employees_and_average_salaries`, `products_and_services_portfolio`, `client_segments_and_wealth`) or `generate_custom_sql_chart_a2ui(..., schema="INDUSTRY_BANKING")`.
3. **Healthcare (`INDUSTRY_HEALTHCARE` — Oracle Database on GCE)**: Call `generate_healthcare_category_chart_a2ui` (categories: `organization_financials_ranking`, `facilities_hospitals_clinics_staff`, `employee_demographics_and_salaries`, `top_and_not_selling_services_operations`, `regional_demand_hotspots`, `buyers_patients_and_commercial_units`, `campaigns_and_annual_conferences`) or `generate_custom_sql_chart_a2ui(..., schema="INDUSTRY_HEALTHCARE")`.
4. **Sports / NFL (`SPORTS_NFL` — Oracle Autonomous AI Database 26ai)**: Call `generate_nfl_category_chart_a2ui` (categories: `championship_cities`, `super_bowl_winners`, `championship_td_leaders`, `passing_leaders`, `rushing_leaders`, `receiving_leaders`, `coaching_leaders`, `team_win_totals`, `attendance_trends`, `roof_scoring_split`, `draft_value_leaders`) or `generate_custom_sql_chart_a2ui(..., schema="SPORTS_NFL")`.
5. **Custom Enterprise Schemas**: Call `generate_custom_sql_chart_a2ui(sql_query=..., title=..., schema="<CUSTOM_SCHEMA>")`.
6. NEVER output raw A2UI JSON or fake Markdown image tags like `![...](image_....png)` in your text response—the tool automatically queues the `<a2a_datapart_json>` A2UI surface part (`VegaChart` + `DataGrid` + Co-Branded Logo Header + 4-Card KPI Ribbon + Color-Themed Breakdown) for Gemini Enterprise.
7. In your Markdown narrative alongside the A2UI surface, use **bold headers**, **bulleted executive takeaways**, and a **clean Markdown summary table** highlighting top performers, exact counts, and percentage shares.
""",
        tools=[
            generate_retail_category_chart_a2ui,
            generate_banking_category_chart_a2ui,
            generate_healthcare_category_chart_a2ui,
            generate_nfl_category_chart_a2ui,
            generate_custom_sql_chart_a2ui,
            render_dml_mutation_receipt_a2ui,
            render_executive_branding_banner_a2ui,
        ],
    )
