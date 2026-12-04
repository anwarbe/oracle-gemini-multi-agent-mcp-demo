"""Comprehensive verification tests for the `INDUSTRY_RETAIL` schema (`INDUSTRY_RETAIL_APP`).

Verifies:
1. All 20 US Retail Leaders (`WMT`, `AMZN`, `COST`, `KR`, `HD`, `CVS`, `WBA`, `TGT`, `LOW`,
   `ACI`, `AAPL`, `PUBLIX`, `ADUSA`, `ALDI`, `TJX`, `HEB`, `DG`, `BBY`, `ACE`, `MACYS`).
2. Multi-table relational integrity across all 9 `RETAIL_*` tables and 2 views:
   - `RETAIL_COMPANIES` (20 rows)
   - `RETAIL_FINANCIALS` (1,000 rows: revenue, debt, margins, FCF, e-commerce)
   - `RETAIL_STORES_LOCATIONS` (500 rows: store counts, locations, sq ft, foot traffic)
   - `RETAIL_EMPLOYEES_DEMOGRAPHICS` (200 rows: headcount, age cohorts, demographics, salary ranges per position)
   - `RETAIL_PRODUCTS` (240 rows: `TOP_SELLING`, `STEADY_SELLING`, `NOT_SELLING`)
   - `RETAIL_REGIONAL_DEMAND` (160 rows: regions with most demand, online vs in-store)
   - `RETAIL_BUYER_SEGMENTS` (100 rows: types of buyers, cohorts, income tiers)
   - `RETAIL_CAMPAIGNS_MARKETING` (120 rows: campaigns, ROAS, annual sales frequency)
   - `RETAIL_AUDIT_LOG` + views `RETAIL_COMPANY_360_SUMMARY_V`, `RETAIL_PRODUCT_PERFORMANCE_V`
3. All 7 curated analytical categories in `query_retail_analytics_summary`.
4. Governed DML updates (`update_retail_company_or_product`) and audit log verification in `RETAIL_AUDIT_LOG`.
5. A2UI v0.9 chart generation (`generate_retail_category_chart_a2ui`).
"""

from __future__ import annotations

from agents.subagents.chart_viz_subagent import (
    generate_custom_sql_chart_a2ui,
    generate_retail_category_chart_a2ui,
    pop_pending_a2ui_payloads,
)
from mcp_server.oracle_mcp_server import (
    compare_mcp_backends_live,
    describe_retail_table_schema,
    execute_read_only_retail_sql,
    list_recent_audit_logs,
    list_retail_schema_tables_and_counts,
    query_retail_analytics_summary,
    update_retail_company_or_product,
)

EXPECTED_20_RETAIL_IDS = {
    "WMT",
    "AMZN",
    "COST",
    "KR",
    "HD",
    "CVS",
    "WBA",
    "TGT",
    "LOW",
    "ACI",
    "AAPL",
    "PUBLIX",
    "ADUSA",
    "ALDI",
    "TJX",
    "HEB",
    "DG",
    "BBY",
    "ACE",
    "MACYS",
}


def test_retail_schema_tables_and_row_counts():
    """Verify all 8 core `RETAIL_*` data tables and 2 views are populated with public retail data."""
    res = list_retail_schema_tables_and_counts()
    assert res["status"] == "success"
    assert res["schema"] == "INDUSTRY_RETAIL"
    counts = res["table_row_counts"]
    assert counts["RETAIL_COMPANIES"] == 20
    assert counts["RETAIL_FINANCIALS"] == 1000
    assert counts["RETAIL_STORES_LOCATIONS"] == 500
    assert counts["RETAIL_EMPLOYEES_DEMOGRAPHICS"] == 200
    assert counts["RETAIL_PRODUCTS"] == 240
    assert counts["RETAIL_REGIONAL_DEMAND"] == 160
    assert counts["RETAIL_BUYER_SEGMENTS"] == 100
    assert counts["RETAIL_CAMPAIGNS_MARKETING"] == 120
    assert "RETAIL_COMPANY_360_SUMMARY_V" in res["views"]
    assert "RETAIL_PRODUCT_PERFORMANCE_V" in res["views"]


def test_all_20_retailers_and_views():
    """Verify all 20 requested retailers exist and can be queried via `RETAIL_COMPANY_360_SUMMARY_V`."""
    res = execute_read_only_retail_sql(
        "SELECT company_id, company_name, latest_revenue_usd_millions, latest_total_debt_usd_millions, "
        "total_us_stores, total_employees, annual_sales_events_count "
        "FROM RETAIL_COMPANY_360_SUMMARY_V ORDER BY latest_revenue_usd_millions DESC"
    )
    assert res["status"] == "success"
    assert res["row_count"] == 20
    found_ids = {r["COMPANY_ID"] for r in res["rows"]}
    assert found_ids == EXPECTED_20_RETAIL_IDS
    # Walmart (#1) and Amazon (#2) should have positive revenue and employee counts
    wmt = next(r for r in res["rows"] if r["COMPANY_ID"] == "WMT")
    assert float(wmt["LATEST_REVENUE_USD_MILLIONS"]) > 600000
    assert int(wmt["TOTAL_EMPLOYEES"]) >= 1500000


def test_describe_retail_tables_and_product_selling_statuses():
    """Verify `describe_retail_table_schema` and `TOP_SELLING` / `STEADY_SELLING` / `NOT_SELLING` products."""
    desc = describe_retail_table_schema("RETAIL_PRODUCTS")
    assert desc["status"] == "success"
    assert "SELLING_STATUS" in desc["columns"]
    assert len(desc["sample_rows"]) == 5

    status_res = execute_read_only_retail_sql(
        "SELECT selling_status, COUNT(*) AS cnt FROM RETAIL_PRODUCTS GROUP BY selling_status"
    )
    assert status_res["status"] == "success"
    status_map = {r["SELLING_STATUS"]: int(r["CNT"]) for r in status_res["rows"]}
    assert status_map.get("TOP_SELLING", 0) > 0
    assert status_map.get("STEADY_SELLING", 0) > 0
    assert status_map.get("NOT_SELLING", 0) > 0


def test_all_7_retail_analytics_summary_categories():
    """Verify all 7 curated analytical categories in `query_retail_analytics_summary`."""
    categories = [
        "company_financials_ranking",
        "store_footprint_and_locations",
        "employee_demographics_and_salaries",
        "top_and_not_selling_products",
        "regional_demand_hotspots",
        "buyer_types_and_personas",
        "campaigns_and_annual_sales",
    ]
    for cat in categories:
        res = query_retail_analytics_summary(category=cat, company_id="Walmart", top_n=10)
        assert res["status"] == "success", f"Category {cat} failed: {res}"
        assert res["resolved_company_id"] == "WMT"
        assert res["row_count"] >= 1


def test_governed_retail_dml_mutation_and_audit_log():
    """Verify `update_retail_company_or_product` logs before/after snapshots to `RETAIL_AUDIT_LOG` and restores cleanly."""
    before_q = execute_read_only_retail_sql(
        "SELECT total_us_stores, annual_sales_events_count FROM RETAIL_COMPANIES WHERE company_id = 'COST'"
    )
    orig_stores = int(before_q["rows"][0]["TOTAL_US_STORES"])
    orig_sales = int(before_q["rows"][0]["ANNUAL_SALES_EVENTS_COUNT"])

    upd = update_retail_company_or_product(
        company_id="Costco",
        new_us_store_count=orig_stores + 5,
        new_annual_sales_events_count=orig_sales + 1,
    )
    assert upd["status"] == "success"
    assert upd["schema"] == "INDUSTRY_RETAIL"
    assert upd["audit_table"] == "RETAIL_AUDIT_LOG"
    assert upd["audit_id"] is not None

    # Verify audit log entry exists in RETAIL_AUDIT_LOG
    logs = list_recent_audit_logs(limit=5, schema="INDUSTRY_RETAIL")
    assert logs["status"] == "success"
    assert any(int(r["AUDIT_ID"]) == int(upd["audit_id"]) for r in logs["rows"])

    # Restore original values
    restore = update_retail_company_or_product(
        company_id="COST",
        new_us_store_count=orig_stores,
        new_annual_sales_events_count=orig_sales,
    )
    assert restore["status"] == "success"


def test_retail_a2ui_chart_generation():
    """Verify `generate_retail_category_chart_a2ui` and `generate_custom_sql_chart_a2ui` for `INDUSTRY_RETAIL`."""
    pop_pending_a2ui_payloads()
    chart_res = generate_retail_category_chart_a2ui(
        category="company_financials_ranking",
        chart_type="bar",
        fiscal_year=2024,
        top_n=10,
    )
    assert chart_res["status"] == "success"
    assert chart_res["schema"] == "INDUSTRY_RETAIL"
    assert chart_res["row_count"] == 10
    assert chart_res["a2ui_surface_queued"] is True

    custom_res = generate_custom_sql_chart_a2ui(
        sql_query="SELECT company_name, annual_sales_events_count FROM RETAIL_COMPANIES ORDER BY annual_sales_events_count DESC",
        title="Annual Major Sales Events per Retailer",
        chart_type="horizontal_bar",
        x_field="COMPANY_NAME",
        y_field="ANNUAL_SALES_EVENTS_COUNT",
        schema="INDUSTRY_RETAIL",
    )
    assert custom_res["status"] == "success"
    assert custom_res["row_count"] == 20
    queued = pop_pending_a2ui_payloads()
    assert len(queued) == 2


def test_retail_on_oracle_basedb_26ai_and_all_mcp_mechanisms():
    """Verify INDUSTRY_RETAIL runs on Oracle AI Database 26ai Base Database across all live MCP mechanisms."""
    counts_res = list_retail_schema_tables_and_counts()
    assert counts_res["connection_profile"] == "oracle_basedb_26ai_retail_app"
    assert counts_res["topology"] == "basedb"
    assert counts_res["db_version"] == "26ai"

    env_res = execute_read_only_retail_sql(
        "SELECT SYS_CONTEXT('USERENV', 'DB_NAME') AS db_name, "
        "SYS_CONTEXT('USERENV', 'SERVER_HOST') AS server_host, "
        "SYS_CONTEXT('USERENV', 'SESSION_USER') AS session_user, "
        "SYS_CONTEXT('USERENV', 'CURRENT_SCHEMA') AS current_schema "
        "FROM DUAL"
    )
    assert env_res["status"] == "success"
    row = env_res["rows"][0]
    assert row["DB_NAME"]
    assert row["SERVER_HOST"]
    assert row["SESSION_USER"] == "INDUSTRY_RETAIL_APP"
    assert row["CURRENT_SCHEMA"] == "INDUSTRY_RETAIL"

    cmp_res = compare_mcp_backends_live(schema="INDUSTRY_RETAIL")
    assert cmp_res["status"] == "success"
    results = {b["mcp_backend"]: b for b in cmp_res["benchmarks"]}
    for backend in (
        "gcp_managed_oracle_mcp",
        "oracle_ords_mcp",
        "custom_fastmcp",
        "mcp_toolbox_cloud_run",
        "oracle_sqlcl_mcp",
    ):
        assert results[backend]["status"] == "success", f"Backend {backend} failed on BaseDB: {results[backend]}"
        assert results[backend]["row_count"] >= 1

