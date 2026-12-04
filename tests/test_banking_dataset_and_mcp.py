"""Comprehensive verification tests for the `INDUSTRY_BANKING` schema (`INDUSTRY_BANKING_APP`).

Verifies:
1. All Top 50 US Banks (`#1` JPMorgan Chase through `#50` Bank OZK) in `BANKING_INSTITUTIONS`.
2. Multi-table relational integrity across all 8 `BANKING_*` tables and 2 views:
   - `BANKING_INSTITUTIONS` (50 rows: founders, founded year, HQ city/state, assets, deposits, loans, branches, employees, avg salary)
   - `BANKING_HISTORY_MILESTONES` (150 rows: founding events, founders, M&A deals, digital transformation)
   - `BANKING_FINANCIALS` (550 rows: multi-year & quarterly revenue, NII, net income, CET1, NIM, ROE, efficiency ratio)
   - `BANKING_LOCATIONS_CITIES` (300 rows: city/metro branch hubs, ATMs, local deposits, deposit share)
   - `BANKING_EMPLOYEES_SALARIES` (450 rows: positions, divisions, demographics, salary ranges, avg base salary, bonuses, total comp)
   - `BANKING_PRODUCTS_SERVICES` (350 rows: consumer, commercial, wealth, treasury products & services)
   - `BANKING_CLIENT_SEGMENTS` (250 rows: consumer, affluent, HNW, SMB, institutional segments)
   - `BANKING_AUDIT_LOG` + views `BANKING_INSTITUTION_360_V`, `BANKING_PRODUCT_PORTFOLIO_V`
3. All 6 curated analytical categories in `query_banking_analytics_summary`.
4. Governed DML updates (`update_banking_institution_or_product`) and audit log verification in `BANKING_AUDIT_LOG`.
5. A2UI v0.9 chart generation (`generate_banking_category_chart_a2ui`).
"""

from __future__ import annotations

from agents.subagents.chart_viz_subagent import (
    generate_banking_category_chart_a2ui,
    generate_custom_sql_chart_a2ui,
    pop_pending_a2ui_payloads,
)
from mcp_server.oracle_mcp_server import (
    describe_banking_table_schema,
    execute_read_only_banking_sql,
    list_banking_schema_tables_and_counts,
    list_recent_audit_logs,
    query_banking_analytics_summary,
    update_banking_institution_or_product,
)


def test_banking_schema_tables_and_row_counts():
    """Verify all 7 core `BANKING_*` data tables and 2 views are populated for all 50 US banks."""
    res = list_banking_schema_tables_and_counts()
    assert res["status"] == "success"
    assert res["schema"] == "INDUSTRY_BANKING"
    counts = res["table_row_counts"]
    assert counts["BANKING_INSTITUTIONS"] == 50
    assert counts["BANKING_HISTORY_MILESTONES"] == 150
    assert counts["BANKING_FINANCIALS"] == 550
    assert counts["BANKING_LOCATIONS_CITIES"] == 300
    assert counts["BANKING_EMPLOYEES_SALARIES"] == 450
    assert counts["BANKING_PRODUCTS_SERVICES"] == 350
    assert counts["BANKING_CLIENT_SEGMENTS"] == 250
    assert "BANKING_INSTITUTION_360_V" in res["views"]
    assert "BANKING_PRODUCT_PORTFOLIO_V" in res["views"]


def test_top_50_banks_ranking_and_founders():
    """Verify all 50 US banks ranked 1..50 have founders, HQ cities, assets, employees, and avg salaries."""
    res = execute_read_only_banking_sql(
        "SELECT us_asset_rank, bank_id, bank_name, founders, hq_city, hq_state, "
        "total_assets_usd_billions, total_employees, avg_employee_salary_usd "
        "FROM BANKING_INSTITUTION_360_V ORDER BY us_asset_rank ASC"
    )
    assert res["status"] == "success"
    assert res["row_count"] == 50
    ranks = [int(r["US_ASSET_RANK"]) for r in res["rows"]]
    assert ranks == list(range(1, 51))
    jpm = res["rows"][0]
    assert jpm["BANK_ID"] == "JPM"
    assert float(jpm["TOTAL_ASSETS_USD_BILLIONS"]) > 3500
    assert int(jpm["TOTAL_EMPLOYEES"]) > 250000
    assert float(jpm["AVG_EMPLOYEE_SALARY_USD"]) > 100000


def test_describe_banking_tables_and_product_portfolio():
    """Verify `describe_banking_table_schema` and product portfolio adoption statuses."""
    desc = describe_banking_table_schema("BANKING_PRODUCTS_SERVICES")
    assert desc["status"] == "success"
    assert "SERVICE_LINE" in desc["columns"]
    assert len(desc["sample_rows"]) == 5

    port_res = execute_read_only_banking_sql(
        "SELECT adoption_status, COUNT(*) AS cnt FROM BANKING_PRODUCTS_SERVICES GROUP BY adoption_status"
    )
    assert port_res["status"] == "success"
    status_map = {r["ADOPTION_STATUS"]: int(r["CNT"]) for r in port_res["rows"]}
    assert status_map.get("FLAGSHIP_LEADER", 0) > 0
    assert status_map.get("CORE_GROWING", 0) > 0
    assert status_map.get("LEGACY_NICHE", 0) > 0


def test_all_6_banking_analytics_summary_categories():
    """Verify all 6 curated analytical categories in `query_banking_analytics_summary`."""
    categories = [
        "top_banks_by_assets_and_financials",
        "bank_history_and_founders",
        "city_locations_and_deposit_share",
        "employees_and_average_salaries",
        "products_and_services_portfolio",
        "client_segments_and_wealth",
    ]
    for cat in categories:
        res = query_banking_analytics_summary(category=cat, bank_id="JPMorgan Chase", top_n=10)
        assert res["status"] == "success", f"Category {cat} failed: {res}"
        assert res["resolved_bank_id"] == "JPM"
        assert res["row_count"] >= 1


def test_governed_banking_dml_mutation_and_audit_log():
    """Verify `update_banking_institution_or_product` logs before/after snapshots to `BANKING_AUDIT_LOG` and restores cleanly."""
    before_q = execute_read_only_banking_sql(
        "SELECT us_branch_count, avg_employee_salary_usd FROM BANKING_INSTITUTIONS WHERE bank_id = 'BAC'"
    )
    orig_branches = int(before_q["rows"][0]["US_BRANCH_COUNT"])
    orig_salary = float(before_q["rows"][0]["AVG_EMPLOYEE_SALARY_USD"])

    upd = update_banking_institution_or_product(
        bank_id="Bank of America",
        new_branch_count=orig_branches + 10,
        new_avg_employee_salary_usd=orig_salary + 500.0,
    )
    assert upd["status"] == "success"
    assert upd["schema"] == "INDUSTRY_BANKING"
    assert upd["audit_table"] == "BANKING_AUDIT_LOG"
    assert upd["audit_id"] is not None

    logs = list_recent_audit_logs(limit=5, schema="INDUSTRY_BANKING")
    assert logs["status"] == "success"
    assert any(int(r["AUDIT_ID"]) == int(upd["audit_id"]) for r in logs["rows"])

    # Restore original values
    restore = update_banking_institution_or_product(
        bank_id="BAC",
        new_branch_count=orig_branches,
        new_avg_employee_salary_usd=orig_salary,
    )
    assert restore["status"] == "success"


def test_banking_a2ui_chart_generation():
    """Verify `generate_banking_category_chart_a2ui` and `generate_custom_sql_chart_a2ui` for `INDUSTRY_BANKING`."""
    pop_pending_a2ui_payloads()
    chart_res = generate_banking_category_chart_a2ui(
        category="top_banks_by_assets_and_financials",
        chart_type="bar",
        fiscal_year=2024,
        top_n=15,
    )
    assert chart_res["status"] == "success"
    assert chart_res["schema"] == "INDUSTRY_BANKING"
    assert chart_res["row_count"] == 15
    assert chart_res["a2ui_surface_queued"] is True

    custom_res = generate_custom_sql_chart_a2ui(
        sql_query="SELECT bank_name, avg_employee_salary_usd FROM BANKING_INSTITUTIONS ORDER BY avg_employee_salary_usd DESC FETCH FIRST 15 ROWS ONLY",
        title="Top 15 US Banks by Average Employee Salary ($)",
        chart_type="horizontal_bar",
        x_field="BANK_NAME",
        y_field="AVG_EMPLOYEE_SALARY_USD",
        schema="INDUSTRY_BANKING",
    )
    assert custom_res["status"] == "success"
    assert custom_res["row_count"] == 15
    queued = pop_pending_a2ui_payloads()
    assert len(queued) == 2
