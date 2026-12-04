"""Validation tests for A2UI v0.9 payloads and Oracle Redwood + Google Cloud brand themes."""

from __future__ import annotations

import json
import pytest

from agents.a2ui_builder import (
    ALLOWED_USAGE_HINTS,
    BRAND_LOGOS,
    BRAND_PALETTE,
    GEMINI_ENTERPRISE_A2UI_CATALOG_URI,
    ORACLE_GCP_CHART_SEQUENCE,
    build_analytics_a2ui_dashboard,
    build_cobranded_executive_banner_a2ui,
    build_dml_mutation_a2ui_card,
    make_adk_a2ui_parts,
)


@pytest.mark.parametrize(
    "chart_type",
    ["bar", "horizontal_bar", "grouped_bar", "pie", "donut", "line", "area", "scatter"],
)
def test_a2ui_v09_dashboard_compliance_all_chart_types(chart_type: str):
    """Verify every chart type adheres strictly to Gemini Enterprise A2UI v0.9 rules."""
    sample_rows = [
        {"PLAYER_NAME": "Patrick Mahomes", "TEAM_ABBR": "KC", "PASSING_YARDS": "4839", "PASSING_TDS": 38},
        {"PLAYER_NAME": "Josh Allen", "TEAM_ABBR": "BUF", "PASSING_YARDS": "4306", "PASSING_TDS": 29},
        {"PLAYER_NAME": "Joe Burrow", "TEAM_ABBR": "CIN", "PASSING_YARDS": "4918", "PASSING_TDS": 43},
    ]

    result = build_analytics_a2ui_dashboard(
        title="# Top NFL Quarterbacks (2006-2025)",
        subtitle="Oracle AI Database 26ai • Google Cloud GEAP",
        narrative_summary="Comparing passing leaders with Oracle Redwood & Google Cloud brand colors.",
        rows=sample_rows,
        chart_type=chart_type,
        x_field="PLAYER_NAME",
        y_field="PASSING_YARDS",
        color_field="TEAM_ABBR",
        use_canvas=(chart_type in ("pie", "line")),
    )

    assert result["catalog_id"] == GEMINI_ENTERPRISE_A2UI_CATALOG_URI
    assert result["datapart_wrapped"].startswith("<a2a_datapart_json>")
    assert result["datapart_wrapped"].endswith("</a2a_datapart_json>")

    messages = result["messages"]
    assert len(messages) == 3
    assert messages[0]["version"] == "v0.9"
    assert messages[0]["createSurface"]["catalogId"] == GEMINI_ENTERPRISE_A2UI_CATALOG_URI
    assert messages[1]["version"] == "v0.9"
    assert "updateDataModel" in messages[1]

    data_model = messages[1]["updateDataModel"]["value"]
    assert "chartSpec" in data_model
    assert "tableData" in data_model
    assert data_model["tableData"]["spec"] == {}
    assert isinstance(data_model["tableData"]["data"][0]["PASSING_YARDS"], int)

    spec = data_model["chartSpec"]
    assert spec["config"]["range"]["category"] == ORACLE_GCP_CHART_SEQUENCE
    assert BRAND_PALETTE["oracle_red"] in ORACLE_GCP_CHART_SEQUENCE
    assert BRAND_PALETTE["google_blue"] in ORACLE_GCP_CHART_SEQUENCE

    components = messages[2]["updateComponents"]["components"]
    comp_by_id = {c["id"]: c for c in components}
    assert "root" in comp_by_id
    assert "hdr_card" in comp_by_id
    assert "kpi_ribbon_row" in comp_by_id
    assert "hl_card" in comp_by_id

    image_urls = [c.get("url") for c in components if c["component"] == "MaterialImage"]
    assert BRAND_LOGOS["oracle_logo"] in image_urls
    assert BRAND_LOGOS["google_cloud_logo"] in image_urls
    assert BRAND_LOGOS["gemini_enterprise_logo"] in image_urls

    for comp in components:
        ctype = comp["component"]
        if ctype == "MaterialText":
            hint = comp.get("usageHint")
            assert hint in ALLOWED_USAGE_HINTS, f"Invalid usageHint: {hint}"
            assert not comp["text"].startswith("#"), "Markdown '#' must be stripped when usageHint is set"
        elif ctype == "RichTable":
            assert comp["tableData"] == {"path": "/tableData"}
        elif ctype == "VegaChart":
            assert comp["spec"] == {"path": "/chartSpec"}
        elif ctype == "Canvas":
            # Canvas must wrap a single MaterialColumn child
            assert len(comp["children"]) == 1
            child_comp = comp_by_id[comp["children"][0]]
            assert child_comp["component"] == "MaterialColumn"

    # Verify Gemini Enterprise inline UI Part wrapping (v0.9 & v0.8)
    parts = make_adk_a2ui_parts(messages)
    assert len(parts) == 3
    for idx, p in enumerate(parts):
        assert p.inline_data.mime_type == "text/plain"
        raw = p.inline_data.data.decode("utf-8")
        assert raw.startswith("<a2a_datapart_json>")
        assert raw.endswith("</a2a_datapart_json>")
        inner = json.loads(raw.removeprefix("<a2a_datapart_json>").removesuffix("</a2a_datapart_json>"))
        assert inner["metadata"]["mimeType"] == "application/json+a2ui"
        assert inner["data"] == messages[idx]

    # Verify ungated production A2UI v0.8 wire messages (`beginRendering` + `surfaceUpdate`)
    v08_msgs = result["v08_messages"]
    assert len(v08_msgs) == 2
    assert "version" not in v08_msgs[0]
    assert "version" not in v08_msgs[1]
    assert v08_msgs[0]["beginRendering"]["surfaceId"] == result["surface_id"]
    assert v08_msgs[1]["surfaceUpdate"]["surfaceId"] == result["surface_id"]

    v08_comps = v08_msgs[1]["surfaceUpdate"]["components"]
    v08_by_id = {c["id"]: c for c in v08_comps}
    root_id = v08_msgs[0]["beginRendering"]["root"]
    assert root_id in v08_by_id

    for c in v08_comps:
        assert c["id"].startswith(f"c_{result['surface_id']}_")
        comp_dict = c["component"]
        ctype_v08 = list(comp_dict.keys())[0]
        cprops = comp_dict[ctype_v08]
        if ctype_v08 in ("Column", "Row"):
            for child_id in cprops["children"]["explicitList"]:
                assert child_id in v08_by_id, f"Missing child {child_id}"
        elif ctype_v08 == "Card":
            assert cprops["child"] in v08_by_id
        elif ctype_v08 == "Text":
            assert "literalString" in cprops["text"]
        elif ctype_v08 == "VegaChart":
            assert cprops["spec"]["$schema"] == "https://vega.github.io/schema/vega-lite/v5.json"
            assert cprops["spec"]["config"]["range"]["category"] == ORACLE_GCP_CHART_SEQUENCE
        elif ctype_v08 == "DataGrid":
            assert isinstance(cprops["rowData"], list)
            assert "fields" in cprops["schema"]

    hdr_text = v08_by_id[f"c_{result['surface_id']}_hdr_text"]["component"]["Text"]["text"]["literalString"]
    assert BRAND_LOGOS["oracle_logo"] in hdr_text
    assert BRAND_LOGOS["google_cloud_logo"] in hdr_text
    assert BRAND_LOGOS["gemini_enterprise_logo"] in hdr_text
    assert BRAND_PALETTE["oracle_red"] in hdr_text
    assert BRAND_PALETTE["google_blue"] in hdr_text
    assert "AI Database 26ai (SPORTS_NFL)" not in hdr_text
    assert "ORACLE REDWOOD &times; GOOGLE CLOUD GEMINI ENTERPRISE" not in hdr_text


def test_dml_mutation_receipt_a2ui_card():
    """Verify DML mutation receipt card produces valid v0.9 A2UI with before/after diff RichTable."""
    card = build_dml_mutation_a2ui_card(
        {
            "operation_type": "UPDATE_GAME",
            "target_table": "NFL_GAMES",
            "target_pk": "2024_01_BAL_KC",
            "summary": "Updated score and attendance for 2024_01_BAL_KC",
            "audit_id": 42,
            "rows_affected": 3,
            "before": {"HOME_SCORE": 27, "ATTENDANCE": 73500},
            "after": {"HOME_SCORE": 31, "ATTENDANCE": 76416},
        }
    )
    assert card["catalog_id"] == GEMINI_ENTERPRISE_A2UI_CATALOG_URI
    assert len(card["messages"]) == 3
    components = card["messages"][2]["updateComponents"]["components"]
    comp_types = {c["component"] for c in components}
    assert "MaterialCard" in comp_types
    assert "RichTable" in comp_types


def test_cobranded_executive_banner_a2ui():
    """Verify co-branded executive banner includes doubled Google Cloud logo, dynamic $DATABASE_TYPE/$INDUSTRY title, and updated narrative."""
    retail_banner = build_cobranded_executive_banner_a2ui(
        context_text="Top 20 US Retail Leaders revenue comparison for Walmart, Amazon, and Costco in INDUSTRY_RETAIL"
    )
    assert retail_banner["catalog_id"] == GEMINI_ENTERPRISE_A2UI_CATALOG_URI
    assert len(retail_banner["messages"]) == 3
    components = retail_banner["messages"][2]["updateComponents"]["components"]
    image_urls = [c.get("url") for c in components if c["component"] == "MaterialImage"]
    assert BRAND_LOGOS["oracle_logo"] in image_urls
    assert BRAND_LOGOS["google_cloud_logo"] in image_urls
    assert BRAND_LOGOS["gemini_enterprise_logo"] in image_urls

    # Check doubled Google Cloud logo size in v0.9 and v0.8
    gcloud_imgs = [
        c for c in components
        if c["component"] == "MaterialImage" and c.get("url") == BRAND_LOGOS["google_cloud_logo"]
    ]
    assert gcloud_imgs[0]["width"] == "308px"
    assert gcloud_imgs[0]["height"] == "68px"

    v08_hdr_html = retail_banner["v08_messages"][1]["surfaceUpdate"]["components"][0]["component"]["Text"]["text"]["literalString"]
    assert 'height="56" width="171" alt="Google Cloud"' in v08_hdr_html
    assert "Oracle Base Database 26ai Google Cloud Retail Intelligence" in v08_hdr_html
    assert "Autonomous Database (SPORTS_NFL)" not in v08_hdr_html
    assert "Vertex AI Agent Engine" not in v08_hdr_html
    assert "Live conversational analytics and governed data operations powered by Oracle on Google Cloud" in v08_hdr_html
    assert "Oracle Redwood and Google Cloud" not in v08_hdr_html

    banking_banner = build_cobranded_executive_banner_a2ui(
        context_text="Top 5 US Banks by consolidated assets: JPMorgan Chase, Bank of America, Citigroup in INDUSTRY_BANKING"
    )
    v08_bank_html = banking_banner["v08_messages"][1]["surfaceUpdate"]["components"][0]["component"]["Text"]["text"]["literalString"]
    assert "Oracle Autonomous AI Database 26ai Google Cloud Banking Intelligence" in v08_bank_html

    nfl_banner = build_cobranded_executive_banner_a2ui(
        context_text="Patrick Mahomes and Tom Brady Super Bowl passing touchdowns in SPORTS_NFL"
    )
    v08_nfl_html = nfl_banner["v08_messages"][1]["surfaceUpdate"]["components"][0]["component"]["Text"]["text"]["literalString"]
    assert "Oracle Autonomous AI Database 26ai Google Cloud Sports NFL Intelligence" in v08_nfl_html

    healthcare_banner = build_cobranded_executive_banner_a2ui(
        context_text="Top US Healthcare Systems by revenue and hospital count: HCA Healthcare, Mayo Clinic, Kaiser Permanente in INDUSTRY_HEALTHCARE"
    )
    v08_hc_html = healthcare_banner["v08_messages"][1]["surfaceUpdate"]["components"][0]["component"]["Text"]["text"]["literalString"]
    assert "Oracle Database on GCE Google Cloud Healthcare Intelligence" in v08_hc_html

    multi_industry_banner = build_cobranded_executive_banner_a2ui(
        context_text=(
            "Here is a summary of the four industry schemas I can access on your behalf: "
            "1. SPORTS_NFL 2. INDUSTRY_RETAIL 3. INDUSTRY_BANKING 4. INDUSTRY_HEALTHCARE"
        )
    )
    v08_multi_html = multi_industry_banner["v08_messages"][1]["surfaceUpdate"]["components"][0]["component"]["Text"]["text"]["literalString"]
    assert "Oracle on Google Cloud Intelligence" in v08_multi_html
    assert "Retail Intelligence" not in v08_multi_html


def test_dynamic_live_data_engine_and_clean_headers():
    """Verify LIVE DATA ENGINE dynamically reflects GCE vs Autonomous, DataGrid removes ORACLE 26AI, and *_APP usernames are stripped."""
    hc_rows = [
        {"ORG_NAME": "UnitedHealth Group", "ATTRIBUTED_REVENUE_USD_MILLIONS": 2585.8},
        {"ORG_NAME": "Mayo Clinic", "ATTRIBUTED_REVENUE_USD_MILLIONS": 1420.5},
        {"ORG_NAME": "Cleveland Clinic", "ATTRIBUTED_REVENUE_USD_MILLIONS": 1180.0},
    ]
    hc_dash = build_analytics_a2ui_dashboard(
        title="US Healthcare Marketing Campaigns & Annual Conferences",
        subtitle="3 Verified Records • INDUSTRY_HEALTHCARE • Oracle on GCE VM (INDUSTRY_HEALTHCARE_APP)",
        narrative_summary="Healthcare conferences and marketing ROI.",
        rows=hc_rows,
        chart_type="bar",
        x_field="ORG_NAME",
        y_field="ATTRIBUTED_REVENUE_USD_MILLIONS",
    )
    v08_comps = {
        c["id"]: c for c in hc_dash["v08_messages"][1]["surfaceUpdate"]["components"]
    }
    sid = hc_dash["surface_id"]
    hdr_html = v08_comps[f"c_{sid}_hdr_text"]["component"]["Text"]["text"]["literalString"]
    assert "INDUSTRY_HEALTHCARE_APP" not in hdr_html

    kpi4_html = v08_comps[f"c_{sid}_kpi_engine_txt"]["component"]["Text"]["text"]["literalString"]
    assert "Oracle on GCE" in kpi4_html
    assert "Oracle Database on GCE" in kpi4_html
    assert "Oracle 26ai" not in kpi4_html
    assert "Autonomous AI Database" not in kpi4_html

    grid_hdr_html = v08_comps[f"c_{sid}_grid_hdr"]["component"]["Text"]["text"]["literalString"]
    assert "3 VERIFIED RECORDS (CLICK COLUMN HEADERS TO SORT)" in grid_hdr_html
    assert "ORACLE 26AI" not in grid_hdr_html

    retail_rows = [
        {"COMPANY_NAME": "Walmart", "REVENUE_USD_MILLIONS": 648125.0},
        {"COMPANY_NAME": "Amazon", "REVENUE_USD_MILLIONS": 574785.0},
    ]
    retail_dash = build_analytics_a2ui_dashboard(
        title="US Retail Industry Top Companies",
        subtitle="2 Verified Records • INDUSTRY_RETAIL • Oracle BaseDB 26ai",
        narrative_summary="Retail revenue leaders.",
        rows=retail_rows,
        chart_type="bar",
        x_field="COMPANY_NAME",
        y_field="REVENUE_USD_MILLIONS",
    )
    r_sid = retail_dash["surface_id"]
    r_comps = {
        c["id"]: c for c in retail_dash["v08_messages"][1]["surfaceUpdate"]["components"]
    }
    r_kpi4_html = r_comps[f"c_{r_sid}_kpi_engine_txt"]["component"]["Text"]["text"]["literalString"]
    assert "Oracle BaseDB 26ai" in r_kpi4_html
    assert "Oracle Base Database" in r_kpi4_html

    banking_rows = [
        {"BANK_NAME": "JPMorgan Chase", "TOTAL_ASSETS_USD_BILLIONS": 3875.4},
        {"BANK_NAME": "Bank of America", "TOTAL_ASSETS_USD_BILLIONS": 3180.2},
    ]
    banking_dash = build_analytics_a2ui_dashboard(
        title="US Banking Industry Top Institutions",
        subtitle="2 Verified Records • INDUSTRY_BANKING • Oracle Autonomous DB",
        narrative_summary="Banking asset leaders.",
        rows=banking_rows,
        chart_type="bar",
        x_field="BANK_NAME",
        y_field="TOTAL_ASSETS_USD_BILLIONS",
    )
    b_sid = banking_dash["surface_id"]
    b_comps = {
        c["id"]: c for c in banking_dash["v08_messages"][1]["surfaceUpdate"]["components"]
    }
    b_kpi4_html = b_comps[f"c_{b_sid}_kpi_engine_txt"]["component"]["Text"]["text"]["literalString"]
    assert "Oracle Autonomous DB" in b_kpi4_html
    assert "Autonomous AI Database" in b_kpi4_html




