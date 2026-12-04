"""Comprehensive unit and integration tests for `INDUSTRY_HEALTHCARE` (Admin: `INDUSTRY_HEALTHCARE`, App User: `INDUSTRY_HEALTHCARE_APP`) on Oracle Database on GCE."""

from __future__ import annotations

import pytest

from agents.subagents.chart_viz_subagent import (
    generate_custom_sql_chart_a2ui,
    generate_healthcare_category_chart_a2ui,
    pop_pending_a2ui_payloads,
)
from mcp_server.oracle_mcp_server import (
    compare_mcp_backends_live,
    describe_healthcare_table_schema,
    execute_read_only_healthcare_sql,
    list_healthcare_schema_tables_and_counts,
    query_healthcare_analytics_summary,
    set_schema_mcp_backend,
    update_healthcare_organization_or_service,
)


def test_list_healthcare_schema_tables_and_counts():
    """Verify all 8 core HEALTHCARE_* tables are populated with publicly verified US healthcare records."""
    res = list_healthcare_schema_tables_and_counts()
    assert res["status"] == "success"
    assert res["schema"] == "INDUSTRY_HEALTHCARE"
    assert res["connected_user"] == "INDUSTRY_HEALTHCARE_APP"
    counts = res["table_row_counts"]
    assert counts["HEALTHCARE_ORGANIZATIONS"] == 25
    assert counts["HEALTHCARE_FINANCIALS"] == 1125
    assert counts["HEALTHCARE_FACILITIES_LOCATIONS"] == 625
    assert counts["HEALTHCARE_EMPLOYEES_DEMOGRAPHICS"] == 300
    assert counts["HEALTHCARE_SERVICES_OPERATIONS"] == 375
    assert counts["HEALTHCARE_REGIONAL_DEMAND"] == 200
    assert counts["HEALTHCARE_BUYERS_PATIENTS_COMMERCIAL"] == 175
    assert counts["HEALTHCARE_CAMPAIGNS_CONFERENCES"] == 200
    assert sum(counts.values()) >= 3025


@pytest.mark.parametrize(
    "table_name",
    [
        "HEALTHCARE_ORGANIZATIONS",
        "HEALTHCARE_FINANCIALS",
        "HEALTHCARE_FACILITIES_LOCATIONS",
        "HEALTHCARE_EMPLOYEES_DEMOGRAPHICS",
        "HEALTHCARE_SERVICES_OPERATIONS",
        "HEALTHCARE_REGIONAL_DEMAND",
        "HEALTHCARE_BUYERS_PATIENTS_COMMERCIAL",
        "HEALTHCARE_CAMPAIGNS_CONFERENCES",
        "HEALTHCARE_AUDIT_LOG",
    ],
)
def test_describe_healthcare_tables(table_name: str):
    """Verify column metadata introspection works for every `HEALTHCARE_*` table."""
    res = describe_healthcare_table_schema(table_name)
    assert res["status"] == "success"
    assert res["table_name"] == table_name
    assert len(res["columns"]) >= 8


def test_execute_read_only_healthcare_sql_and_views():
    """Verify read-only SQL execution works on base tables and analytical views (`HEALTHCARE_ORG_360_SUMMARY_V`, `HEALTHCARE_SERVICE_PERFORMANCE_V`)."""
    res_360 = execute_read_only_healthcare_sql(
        "SELECT org_id, org_name, latest_revenue_usd_millions, total_hospitals, total_clinics, total_doctors, total_nurses, annual_conferences_count "
        "FROM HEALTHCARE_ORG_360_SUMMARY_V ORDER BY latest_revenue_usd_millions DESC",
        max_rows=25,
    )
    assert res_360["status"] == "success"
    assert res_360["row_count"] == 25
    top_org = res_360["rows"][0]
    assert top_org["ORG_ID"] == "UNH"
    assert float(top_org["LATEST_REVENUE_USD_MILLIONS"]) >= 350000.0
    assert int(top_org["ANNUAL_CONFERENCES_COUNT"]) > 0

    res_svc = execute_read_only_healthcare_sql(
        "SELECT selling_status, SUM(service_count) AS cnt FROM HEALTHCARE_SERVICE_PERFORMANCE_V GROUP BY selling_status ORDER BY selling_status"
    )
    assert res_svc["status"] == "success"
    statuses = {r["SELLING_STATUS"]: int(r["CNT"]) for r in res_svc["rows"]}
    assert statuses["TOP_SELLING"] == 150
    assert statuses["STEADY_SELLING"] == 125
    assert statuses["NOT_SELLING"] == 100


@pytest.mark.parametrize(
    "category",
    [
        "organization_financials_ranking",
        "facilities_hospitals_clinics_staff",
        "employee_demographics_and_salaries",
        "top_and_not_selling_services_operations",
        "regional_demand_hotspots",
        "buyers_patients_and_commercial_units",
        "campaigns_and_annual_conferences",
    ],
)
def test_query_healthcare_analytics_summary_all_categories(category: str):
    """Verify all 7 curated analytical categories in `query_healthcare_analytics_summary` return rich rows."""
    res = query_healthcare_analytics_summary(
        category=category,
        fiscal_year=2024,
        top_n=10,
    )
    assert res["status"] == "success"
    assert res["schema"] == "INDUSTRY_HEALTHCARE"
    assert res["row_count"] > 0

    # Also test filtering by organization (e.g., Mayo Clinic)
    res_mayo = query_healthcare_analytics_summary(
        category=category,
        org_id="Mayo Clinic",
        fiscal_year=2024,
        top_n=10,
    )
    assert res_mayo["status"] == "success"
    assert res_mayo["resolved_org_id"] == "MAYO"
    assert res_mayo["row_count"] > 0


def test_update_healthcare_organization_or_service_and_audit_log():
    """Verify governed CRUD/DML updates on `INDUSTRY_HEALTHCARE` record full before/after JSON snapshots in `HEALTHCARE_AUDIT_LOG`."""
    orig = execute_read_only_healthcare_sql(
        "SELECT total_hospitals, annual_conferences_count FROM HEALTHCARE_ORGANIZATIONS WHERE org_id = 'MAYO'"
    )
    assert orig["status"] == "success"
    orig_hospitals = int(orig["rows"][0]["TOTAL_HOSPITALS"])
    orig_confs = int(orig["rows"][0]["ANNUAL_CONFERENCES_COUNT"])

    upd = update_healthcare_organization_or_service(
        org_id="Mayo Clinic",
        new_total_hospitals=orig_hospitals + 1,
        new_annual_conferences_count=orig_confs + 2,
    )
    assert upd["status"] == "success"
    assert upd["audit_id"] >= 1
    assert upd["after"]["organization"]["TOTAL_HOSPITALS"] == orig_hospitals + 1
    assert upd["after"]["organization"]["ANNUAL_CONFERENCES_COUNT"] == orig_confs + 2

    # Restore original values
    restore = update_healthcare_organization_or_service(
        org_id="MAYO",
        new_total_hospitals=orig_hospitals,
        new_annual_conferences_count=orig_confs,
    )
    assert restore["status"] == "success"


def test_generate_healthcare_category_chart_a2ui():
    """Verify A2UI v0.9 chart generation for `INDUSTRY_HEALTHCARE` and custom SQL charts."""
    pop_pending_a2ui_payloads()
    chart_res = generate_healthcare_category_chart_a2ui(
        category="organization_financials_ranking",
        chart_type="bar",
        fiscal_year=2024,
        top_n=10,
    )
    assert chart_res["status"] == "success"
    assert chart_res["schema"] == "INDUSTRY_HEALTHCARE"
    assert chart_res["row_count"] == 10
    assert chart_res["a2ui_surface_queued"] is True

    queued = pop_pending_a2ui_payloads()
    assert len(queued) == 1

    custom_res = generate_custom_sql_chart_a2ui(
        sql_query="SELECT org_name, annual_conferences_count, latest_revenue_usd_millions FROM HEALTHCARE_ORG_360_SUMMARY_V ORDER BY annual_conferences_count DESC",
        title="Annual Medical Conferences Hosted by Top US Healthcare Systems",
        chart_type="horizontal_bar",
        x_field="ORG_NAME",
        y_field="ANNUAL_CONFERENCES_COUNT",
        schema="INDUSTRY_HEALTHCARE",
    )
    assert custom_res["status"] == "success"
    assert custom_res["row_count"] == 25
    pop_pending_a2ui_payloads()


def test_multi_mcp_backends_showcase_and_switching():
    """Verify live execution and switching across the 5 active MCP mechanisms for INDUSTRY_HEALTHCARE plus optional SQLcl toggle."""
    cmp_res = compare_mcp_backends_live("INDUSTRY_HEALTHCARE")
    assert cmp_res["status"] == "success"
    assert cmp_res["schema"] == "INDUSTRY_HEALTHCARE"
    by_backend = {b["mcp_backend"]: b for b in cmp_res["benchmarks"]}
    assert by_backend["mcp_toolbox_cloud_run"]["status"] == "success"
    assert by_backend["oracle_db_mcp_java_toolkit"]["status"] == "success"
    assert by_backend["oracle_ords_mcp"]["status"] == "success"
    assert by_backend["gcp_managed_oracle_mcp"]["status"] == "success"
    assert by_backend["custom_fastmcp"]["status"] == "success"

    # Verify default Healthcare ad-hoc SQL routes via oracle_db_mcp_java_toolkit
    adhoc_res = execute_read_only_healthcare_sql(
        "SELECT ORG_ID, ORG_NAME FROM HEALTHCARE_ORGANIZATIONS ORDER BY US_REVENUE_RANK FETCH FIRST 3 ROWS ONLY"
    )
    assert adhoc_res["status"] == "success"
    assert adhoc_res["mcp_backend"] == "oracle_db_mcp_java_toolkit"

    # Also verify INDUSTRY_BANKING uses oracle_ords_mcp by default and succeeds on compare_mcp_backends_live
    cmp_bank = compare_mcp_backends_live("INDUSTRY_BANKING")
    assert cmp_bank["status"] == "success"
    bank_by_backend = {b["mcp_backend"]: b for b in cmp_bank["benchmarks"]}
    assert bank_by_backend["oracle_ords_mcp"]["status"] == "success"
    assert bank_by_backend["gcp_managed_oracle_mcp"]["status"] == "success"
    assert bank_by_backend["custom_fastmcp"]["status"] == "success"

    # Switch INDUSTRY_HEALTHCARE explicitly to oracle_ords_mcp, oracle_db_mcp_java_toolkit, and optional oracle_sqlcl_mcp, then reset to default ("both")
    sw_ords = set_schema_mcp_backend("INDUSTRY_HEALTHCARE", "oracle_ords_mcp")
    assert sw_ords["status"] == "success"
    assert sw_ords["active_mcp_backend"] == "oracle_ords_mcp"

    sw_jtk = set_schema_mcp_backend("INDUSTRY_HEALTHCARE", "oracle_db_mcp_java_toolkit")
    assert sw_jtk["status"] == "success"
    assert sw_jtk["active_mcp_backend"] == "oracle_db_mcp_java_toolkit"

    sw_sqlcl = set_schema_mcp_backend("INDUSTRY_HEALTHCARE", "oracle_sqlcl_mcp")
    assert sw_sqlcl["status"] == "success"
    assert sw_sqlcl["active_mcp_backend"] == "oracle_sqlcl_mcp"

    sw_reset = set_schema_mcp_backend("INDUSTRY_HEALTHCARE", "both")
    assert sw_reset["status"] == "success"
