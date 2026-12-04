"""A2UI v0.9 & v0.8 Visual Builder with Dual Oracle Redwood & Google Cloud Brand Themes.

Generates interactive Gemini Enterprise A2UI surfaces across all supported
enterprise domains (`INDUSTRY_RETAIL`, `INDUSTRY_BANKING`, `INDUSTRY_HEALTHCARE`,
`SPORTS_NFL`, and custom Oracle schemas) without altering layout or styling:

  - Catalog ID: `https://www.gstatic.com/vertexaisearch/a2ui/v0_9/gemini_enterprise_composite_catalog.json`
  - Co-Branded Hero Header featuring official gstatic Oracle, Google Cloud, and
    Gemini Enterprise logos with a 5-color brand accent strip
  - Vibrant 4-Card KPI Summary Ribbon & Brand-Colored Ranked Highlights Card
  - Vega-Lite v5 charts (`bar`, `horizontal_bar`, `grouped_bar`, `pie`, `donut`,
    `line`, `area`, `scatter`) using the harmonized Oracle Redwood + Google Cloud sequence
  - Interactive Looker Studio `RichTable` (v0.9) and sortable `DataGrid` (v0.8)
  - Strict `usageHint` enum validation (`h1`..`h5`, `subtitle1`, `subtitle2`, `body1`, `body2`, `caption`)
  - `<a2a_datapart_json>` inline-Part envelope wrapping for Gemini Enterprise UI rendering
"""

from __future__ import annotations

import json
import re
import uuid
from typing import Any, Dict, List, Optional, Sequence, Tuple


# ============================================================================
# Section 1: Catalog Constants, Brand Logos & Color Palettes
# ============================================================================
GEMINI_ENTERPRISE_A2UI_CATALOG_URI = (
    "https://www.gstatic.com/vertexaisearch/a2ui/v0_9/"
    "gemini_enterprise_composite_catalog.json"
)

# Official allowlisted gstatic.com brand logos
ORACLE_LOGO_URL = "https://www.gstatic.com/pantheon/images/clicktodeploy/oracle_large.png"
ORACLE_BADGE_ICON_URL = "https://www.gstatic.com/pantheon/images/migration_center/oracle.png"
GOOGLE_CLOUD_LOGO_URL = "https://www.gstatic.com/payments/images/google_cloud_logo.png"
GEMINI_ENTERPRISE_LOGO_URL = (
    "https://www.gstatic.com/vertexaisearch/images/gemini_enterprise_logo_v1.png"
)
BRAND_LOGOS = {
    "oracle_logo": ORACLE_LOGO_URL,
    "oracle_badge_icon": ORACLE_BADGE_ICON_URL,
    "google_cloud_logo": GOOGLE_CLOUD_LOGO_URL,
    "gemini_enterprise_logo": GEMINI_ENTERPRISE_LOGO_URL,
}

ALLOWED_USAGE_HINTS = {
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "subtitle1",
    "subtitle2",
    "body1",
    "body2",
    "caption",
}

# Official Oracle Redwood + Google Cloud Brand Color Palette
BRAND_PALETTE = {
    "oracle_red": "#C74634",
    "oracle_bark": "#312D2A",
    "oracle_warm_bg": "#FFF8F6",
    "oracle_slate": "#5F6368",
    "google_blue": "#4285F4",
    "google_red": "#EA4335",
    "google_yellow": "#FBBC04",
    "google_green": "#34A853",
    "google_dark_blue": "#1A73E8",
    "google_orange": "#E37400",
    "google_purple": "#9334E6",
    "google_cyan": "#00ACC1",
}

ORACLE_GCP_CHART_SEQUENCE: List[str] = [
    "#4285F4",  # Google Cloud Blue
    "#C74634",  # Oracle Redwood Red
    "#34A853",  # Google Cloud Green
    "#FBBC04",  # Google Cloud Yellow
    "#EA4335",  # Google Cloud Red
    "#9334E6",  # Google Cloud Purple
    "#00ACC1",  # Google Cloud Cyan
    "#E37400",  # Google Cloud Amber
    "#1A73E8",  # Google Deep Blue
    "#188038",  # Google Forest Green
    "#C5221F",  # Crimson Accent
    "#312D2A",  # Oracle Bark
]

# Theme tuples for ranked highlight rows: (accent_hex, soft_bg_hex, dark_text_hex)
HIGHLIGHT_ROW_THEMES: List[Tuple[str, str, str]] = [
    ("#C74634", "#FFF8F6", "#A50E0E"),  # 1: Oracle Redwood
    ("#4285F4", "#F0F6FF", "#1A73E8"),  # 2: Google Cloud Blue
    ("#34A853", "#F2FBF5", "#188038"),  # 3: Google Cloud Green
    ("#E37400", "#FFFDF0", "#B06000"),  # 4: Google Cloud Yellow / Amber
    ("#EA4335", "#FEF3F2", "#C5221F"),  # 5: Google Cloud Red
    ("#9334E6", "#F8F2FF", "#7627BB"),  # 6: Google Cloud Purple
    ("#00ACC1", "#F0FBFD", "#00838F"),  # 7: Google Cloud Cyan
    ("#1A73E8", "#F4F8FF", "#174EA6"),  # 8: Google Royal Blue
]


# ============================================================================
# Section 2: Input Sanitization & Value Coercion Helpers
# ============================================================================
def _sanitize_text_for_usage_hint(text: str, usage_hint: Optional[str]) -> str:
    """Strip leading markdown `#` headers when `usageHint` is set, per GE A2UI rules."""
    cleaned = str(text or "").strip()
    if usage_hint:
        cleaned = re.sub(r"^#+\s*", "", cleaned)
    return cleaned


def _validate_usage_hint(usage_hint: Optional[str]) -> str:
    """Ensure `usageHint` is strictly within the closed v0.9 enum (map `h6` -> `subtitle2`)."""
    if not usage_hint:
        return "body1"
    if usage_hint == "h6":
        return "subtitle2"
    if usage_hint not in ALLOWED_USAGE_HINTS:
        return "body1"
    return usage_hint


def _coerce_numeric(val: Any) -> Any:
    """Coerce numeric strings to `int` or `float` for `RichTable` and `VegaChart`."""
    if val is None or isinstance(val, (int, float, bool)):
        return val
    if isinstance(val, str):
        s = val.strip().replace(",", "")
        if re.fullmatch(r"-?\d+", s):
            try:
                return int(s)
            except ValueError:
                return val
        if re.fullmatch(r"-?\d+\.\d+", s):
            try:
                return float(s)
            except ValueError:
                return val
    return val


def _format_metric_number(val: Any) -> str:
    """Format an integer or float cleanly with commas for KPI cards and badges."""
    coerced = _coerce_numeric(val)
    if isinstance(coerced, bool) or coerced is None:
        return str(val or "N/A")
    if isinstance(coerced, int):
        return f"{coerced:,}"
    if isinstance(coerced, float):
        if coerced.is_integer():
            return f"{int(coerced):,}"
        return f"{coerced:,.1f}"
    return str(coerced)


# ============================================================================
# Section 3: Primitive A2UI v0.9 Component Builders
# ============================================================================
def build_material_text(
    comp_id: str,
    text: str,
    usage_hint: str = "body1",
    style: Optional[Dict[str, str]] = None,
    weight: Optional[float] = None,
) -> Dict[str, Any]:
    """Create a validated `MaterialText` component with optional inline `style` and `weight`."""
    valid_hint = _validate_usage_hint(usage_hint)
    comp: Dict[str, Any] = {
        "id": comp_id,
        "component": "MaterialText",
        "text": _sanitize_text_for_usage_hint(text, valid_hint),
        "usageHint": valid_hint,
    }
    if style:
        comp["style"] = style
    if weight is not None:
        comp["weight"] = weight
    return comp


def build_material_image(
    comp_id: str,
    url: str,
    alt: str,
    width: str = "140px",
    height: str = "34px",
    fit: str = "contain",
    border_radius: Optional[str] = None,
    style: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """Create a schema-valid `MaterialImage` component."""
    comp: Dict[str, Any] = {
        "id": comp_id,
        "component": "MaterialImage",
        "url": url,
        "alt": alt,
        "width": width,
        "height": height,
        "fit": fit,
    }
    if border_radius:
        comp["borderRadius"] = border_radius
    if style:
        comp["style"] = style
    return comp


# ============================================================================
# Section 4: Dynamic Database Topology & Industry Context Resolution
# ============================================================================
def resolve_banner_database_and_industry(
    context_text: str = "",
    schema: Optional[str] = None,
) -> Tuple[str, str, str]:
    """Resolve `($DATABASE_TYPE, $INDUSTRY, formatted_title)` from active database config and industry context.

    - If 0 industries or multiple industries (2, 3, or 4) are referenced, returns the generic title:
      `"Oracle on Google Cloud Intelligence"`
    - If a single industry is referenced, labels with the corresponding data type (`GCE` or `Autonomous`).
    """
    database_type = "Autonomous AI Database 26ai"
    try:
        from config.config_loader import get_active_connection_profile

        prof = get_active_connection_profile()
        topo = (prof.topology or "autonomous_db").lower()
        ver = str(prof.db_version or "26ai")
        if topo == "autonomous_db":
            database_type = f"Autonomous AI Database {ver}"
        elif topo == "exadata":
            database_type = f"Exadata Database@Google Cloud {ver}"
        elif topo == "basedb":
            database_type = f"Base Database Service {ver}"
        elif topo == "gce":
            database_type = "Database on GCE"
        else:
            database_type = f"AI Database {ver}"
    except Exception:
        pass

    norm_schema = (schema or "").strip().upper()
    if norm_schema == "INDUSTRY_RETAIL":
        matched_industries = ["Retail"]
    elif norm_schema == "INDUSTRY_BANKING":
        matched_industries = ["Banking"]
    elif norm_schema == "INDUSTRY_HEALTHCARE":
        matched_industries = ["Healthcare"]
    elif norm_schema == "SPORTS_NFL":
        matched_industries = ["Sports NFL"]
    else:
        combined = f"{schema or ''} {context_text or ''}".upper()
        matched_industries = []

        if (
            "INDUSTRY_RETAIL" in combined
            or "RETAIL_" in combined
            or any(
                kw in combined
                for kw in (
                    "WALMART",
                    "AMAZON",
                    "COSTCO",
                    "KROGER",
                    "HOME DEPOT",
                    "TARGET",
                    "WALGREENS",
                    "LOWE'S",
                    "ALBERTSONS",
                    "PUBLIX",
                    "ALDI",
                    "TJX",
                    "DOLLAR GENERAL",
                    "BEST BUY",
                    "MACY'S",
                    "RETAILER",
                    "RETAIL",
                )
            )
        ):
            matched_industries.append("Retail")

        if (
            "INDUSTRY_BANKING" in combined
            or "BANKING_" in combined
            or any(
                kw in combined
                for kw in (
                    "JPMORGAN",
                    "BANK OF AMERICA",
                    "CITIGROUP",
                    "CITIBANK",
                    "WELLS FARGO",
                    "GOLDMAN SACHS",
                    "MORGAN STANLEY",
                    "U.S. BANK",
                    "TRUIST",
                    "CAPITAL ONE",
                    "BNY MELLON",
                    "STATE STREET",
                    "BANKING",
                    "CONSOLIDATED ASSETS",
                    "DEPOSITS",
                    "CET1",
                )
            )
        ):
            matched_industries.append("Banking")

        if (
            "INDUSTRY_HEALTHCARE" in combined
            or "HEALTHCARE_" in combined
            or any(
                kw in combined
                for kw in (
                    "UNITEDHEALTH",
                    "OPTUM",
                    "HCA HEALTHCARE",
                    "MAYO CLINIC",
                    "CLEVELAND CLINIC",
                    "KAISER PERMANENTE",
                    "ELEVANCE",
                    "CIGNA",
                    "HUMANA",
                    "CENTENE",
                    "COMMONSPIRIT",
                    "ASCENSION",
                    "ADVOCATE HEALTH",
                    "PROVIDENCE",
                    "UPMC",
                    "TRINITY HEALTH",
                    "TENET",
                    "SUTTER HEALTH",
                    "MASS GENERAL",
                    "NORTHWELL",
                    "NEWYORK-PRESBYTERIAN",
                    "INTERMOUNTAIN",
                    "BAYLOR SCOTT",
                    "HEALTHCARE",
                    "HOSPITALS",
                    "CLINICS",
                )
            )
        ):
            matched_industries.append("Healthcare")

        if (
            "SPORTS_NFL" in combined
            or "NFL_" in combined
            or any(
                kw in combined
                for kw in (
                    "NFL",
                    "SUPER BOWL",
                    "TOUCHDOWN",
                    "QUARTERBACK",
                    "PASSING",
                    "RUSHING",
                    "RECEIVING",
                    "STADIUM",
                    "DRAFT PICK",
                )
            )
        ):
            matched_industries.append("Sports NFL")

    if len(matched_industries) != 1:
        return "Oracle on Google Cloud", "Multi-Industry", "Oracle on Google Cloud Intelligence"

    industry = matched_industries[0]
    if industry == "Healthcare":
        database_type = "Database on GCE"
        title = "Oracle Database on GCE Google Cloud Healthcare Intelligence"
    elif industry == "Retail":
        database_type = "Base Database 26ai"
        title = "Oracle Base Database 26ai Google Cloud Retail Intelligence"
    else:
        title = f"Oracle {database_type} Google Cloud {industry} Intelligence"
    return database_type, industry, title


def _resolve_live_data_engine_card(
    title: str = "",
    subtitle: str = "",
    source_badge: str = "",
    clean_rows: Optional[Sequence[Dict[str, Any]]] = None,
) -> Tuple[str, str, str]:
    """Return `(engine_value, sub_v08, sub_v09)` dynamically based on the industry data source and active MCP backend."""
    combined = f"{title or ''} {subtitle or ''} {source_badge or ''}".upper()
    row_keys = set()
    if clean_rows and isinstance(clean_rows[0], dict):
        row_keys = {str(k).upper() for k in clean_rows[0].keys()}

    mcp_suffix = "Google Cloud"
    if re.search(r"\bORDS\b", combined):
        mcp_suffix = "Oracle ORDS HTTPS MCP"
    elif "JAVA TOOLKIT" in combined or "ORACLE DB MCP JAVA TOOLKIT" in combined:
        mcp_suffix = "Oracle DB MCP Java Toolkit"
    elif "SQLCL" in combined or "SQL -MCP" in combined:
        mcp_suffix = "Oracle SQLcl MCP (sql -mcp)"
    elif "TOOLBOX" in combined:
        mcp_suffix = "MCP Toolbox on Cloud Run"
    elif "MANAGED ORACLE MCP" in combined or "ORACLEDATABASE.GOOGLEAPIS.COM" in combined:
        mcp_suffix = "Google Cloud Managed Oracle MCP"
    elif "FASTMCP" in combined or "PYTHON-ORACLEDB" in combined:
        mcp_suffix = "FastMCP + python-oracledb"

    healthcare_cols = {
        "ORG_ID",
        "ORG_NAME",
        "HEALTHCARE_SECTOR",
        "TOTAL_HOSPITALS",
        "HOSPITALS_COUNT",
        "TOTAL_CLINICS",
        "CLINICS_COUNT",
        "DOCTORS_COUNT",
        "NURSES_COUNT",
        "CLINICAL_SERVICE_LINE",
        "ANNUAL_CONFERENCES_FREQUENCY",
        "ANNUAL_CONFERENCES_COUNT",
        "BUYER_OR_PATIENT_NAME",
        "CAMPAIGN_OR_CONFERENCE_NAME",
        "PATIENT_SERVICE_REV_MILLIONS",
    }
    if (
        "INDUSTRY_HEALTHCARE" in combined
        or "HEALTHCARE" in combined
        or "ON GCE" in combined
        or "ORACLE ON GCE" in combined
        or bool(row_keys & healthcare_cols)
    ):
        return (
            "Oracle on GCE",
            f"Oracle Database on GCE • {mcp_suffix}",
            f"**Oracle Database on GCE** • {mcp_suffix}",
        )

    retail_cols = {
        "COMPANY_ID",
        "NRF_US_RANK",
        "RETAIL_SECTOR",
        "ECOMMERCE_REVENUE_USD_MILLIONS",
        "STORE_FORMAT",
        "SKU_CODE",
        "BUYER_TYPE_NAME",
        "ROAS_MULTIPLIER",
    }
    if (
        any(
            kw in combined
            for kw in (
                "INDUSTRY_RETAIL",
                "RETAIL",
                "BASEDB",
                "BASE DATABASE",
            )
        )
        or bool(row_keys & retail_cols)
    ):
        return (
            "Oracle BaseDB 26ai",
            f"Oracle Base Database • {mcp_suffix}",
            f"**Oracle Base Database** • {mcp_suffix}",
        )

    autonomous_cols = {
        "BANK_ID",
        "US_ASSET_RANK",
        "BANK_NAME",
        "TEAM_ABBR",
        "PLAYER_ID",
        "PLAYER_NAME",
        "GAME_ID",
        "COACH_NAME",
        "STADIUM_ID",
    }
    if (
        any(
            kw in combined
            for kw in (
                "INDUSTRY_BANKING",
                "SPORTS_NFL",
                "BANKING",
                "BANK",
                "NFL",
                "AUTONOMOUS",
            )
        )
        or bool(row_keys & autonomous_cols)
    ):
        return (
            "Oracle Autonomous DB",
            f"Autonomous AI Database • {mcp_suffix}",
            f"**Autonomous AI Database** • {mcp_suffix}",
        )

    return (
        "Oracle on Google Cloud",
        f"Autonomous, BaseDB & GCE • {mcp_suffix}",
        f"**Autonomous, BaseDB & GCE** • {mcp_suffix}",
    )


# ============================================================================
# Section 5: A2UI v0.9 Co-Branded Header, KPI Ribbon & Ranked Highlights
# ============================================================================
def _build_cobranded_header_components(
    prefix: str,
    title: str,
    subtitle: str,
    narrative_summary: str,
    source_badge: str = "",
) -> Tuple[List[Dict[str, Any]], str]:
    """Build the top Co-Branded Oracle × Google Cloud × Gemini Enterprise Hero Header Card."""
    del source_badge
    comps: List[Dict[str, Any]] = []

    # Normalize legacy subtitle / narrative if passed and strip any internal *_APP user names
    clean_sub_check = (subtitle or "").strip()
    if "Vertex AI Agent Engine" in clean_sub_check and "Autonomous Database" in clean_sub_check:
        subtitle = ""
    else:
        subtitle = re.sub(r"\s*\([A-Z0-9_]+_APP\)", "", clean_sub_check)
    if "Oracle Redwood and Google Cloud" in (narrative_summary or ""):
        narrative_summary = narrative_summary.replace(
            "Oracle Redwood and Google Cloud.",
            "Oracle on Google Cloud",
        ).replace(
            "Oracle Redwood and Google Cloud",
            "Oracle on Google Cloud",
        )

    # 1. Top Logo Ribbon across the top of the surface
    comps.append(
        build_material_image(
            f"{prefix}_oracle_logo",
            url=ORACLE_LOGO_URL,
            alt="Oracle",
            width="128px",
            height="32px",
            fit="contain",
            border_radius="6px",
        )
    )
    comps.append(
        {
            "id": f"{prefix}_oracle_brand_row",
            "component": "MaterialRow",
            "children": [f"{prefix}_oracle_logo"],
            "align": "center",
            "justify": "start",
            "style": {
                "gap": "8px",
                "backgroundColor": "#FFF1EE",
                "padding": "6px 12px",
                "borderRadius": "10px",
                "border": "1px solid #F5C2B8",
            },
        }
    )

    comps.append(
        build_material_text(
            f"{prefix}_cobrand_plus",
            "**×**",
            "h5",
            style={
                "color": BRAND_PALETTE["oracle_slate"],
                "fontWeight": "700",
                "paddingInline": "6px",
            },
        )
    )

    comps.append(
        build_material_image(
            f"{prefix}_gcloud_logo",
            url=GOOGLE_CLOUD_LOGO_URL,
            alt="Google Cloud",
            width="308px",
            height="68px",
            fit="contain",
        )
    )
    comps.append(
        build_material_image(
            f"{prefix}_gemini_logo",
            url=GEMINI_ENTERPRISE_LOGO_URL,
            alt="Gemini Enterprise",
            width="148px",
            height="26px",
            fit="contain",
        )
    )
    comps.append(
        {
            "id": f"{prefix}_google_brand_row",
            "component": "MaterialRow",
            "children": [f"{prefix}_gcloud_logo", f"{prefix}_gemini_logo"],
            "align": "center",
            "justify": "start",
            "style": {
                "gap": "12px",
                "backgroundColor": "#F0F6FF",
                "padding": "6px 14px",
                "borderRadius": "10px",
                "border": "1px solid #C6DAFC",
            },
        }
    )

    comps.append(
        {
            "id": f"{prefix}_top_logo_bar",
            "component": "MaterialRow",
            "children": [
                f"{prefix}_oracle_brand_row",
                f"{prefix}_cobrand_plus",
                f"{prefix}_google_brand_row",
            ],
            "align": "center",
            "justify": "spaceBetween",
            "style": {
                "flexWrap": "wrap",
                "gap": "10px",
                "width": "100%",
                "paddingBottom": "6px",
            },
        }
    )

    # 2. 5-Color Oracle Redwood + Google Cloud Brand Accent Strip
    stripe_colors = [
        ("oracle_red", "#C74634"),
        ("google_blue", "#4285F4"),
        ("google_red", "#EA4335"),
        ("google_yellow", "#FBBC04"),
        ("google_green", "#34A853"),
    ]
    stripe_ids: List[str] = []
    for cname, chex in stripe_colors:
        seg_id = f"{prefix}_stripe_{cname}"
        stripe_ids.append(seg_id)
        comps.append(
            {
                "id": seg_id,
                "component": "MaterialColumn",
                "children": [],
                "weight": 1,
                "style": {
                    "height": "5px",
                    "backgroundColor": chex,
                    "borderRadius": "999px",
                },
            }
        )
    comps.append(
        {
            "id": f"{prefix}_color_ribbon",
            "component": "MaterialRow",
            "children": stripe_ids,
            "justify": "spaceBetween",
            "align": "center",
            "style": {
                "gap": "6px",
                "width": "100%",
                "marginBlock": "6px 10px",
            },
        }
    )

    # 3. Title + (Optional Subtitle) + Narrative
    comps.append(
        build_material_text(
            f"{prefix}_title",
            title,
            "h3",
            style={
                "color": BRAND_PALETTE["google_dark_blue"],
                "fontWeight": "700",
                "marginTop": "6px",
                "lineHeight": "1.25",
            },
        )
    )
    col_children = [
        f"{prefix}_top_logo_bar",
        f"{prefix}_color_ribbon",
        f"{prefix}_title",
    ]
    if subtitle and subtitle.strip():
        comps.append(
            build_material_text(
                f"{prefix}_subtitle",
                subtitle,
                "subtitle1",
                style={
                    "color": BRAND_PALETTE["oracle_bark"],
                    "fontWeight": "600",
                    "marginTop": "2px",
                },
            )
        )
        col_children.append(f"{prefix}_subtitle")

    comps.append(
        build_material_text(
            f"{prefix}_narrative",
            narrative_summary,
            "body1",
            style={
                "color": "#3C4043",
                "marginTop": "6px",
                "lineHeight": "1.5",
                "backgroundColor": "#F8FAFF",
                "padding": "10px 14px",
                "borderRadius": "8px",
                "borderLeft": f"4px solid {BRAND_PALETTE['google_blue']}",
            },
        )
    )
    col_children.append(f"{prefix}_narrative")

    comps.append(
        {
            "id": f"{prefix}_col",
            "component": "MaterialColumn",
            "children": col_children,
            "justify": "start",
            "style": {"gap": "4px", "width": "100%"},
        }
    )

    card_id = f"{prefix}_card"
    comps.append(
        {
            "id": card_id,
            "component": "MaterialCard",
            "children": [f"{prefix}_col"],
            "appearance": "raised",
            "style": {
                "background": "linear-gradient(135deg, #FFF8F6 0%, #FFFFFF 50%, #F0F6FF 100%)",
                "borderTop": f"5px solid {BRAND_PALETTE['oracle_red']}",
                "borderBottom": f"3px solid {BRAND_PALETTE['google_blue']}",
                "borderRadius": "16px",
                "padding": "16px 20px",
                "boxShadow": "0 4px 14px rgba(26, 115, 232, 0.10)",
            },
        }
    )
    return comps, card_id


def _build_kpi_ribbon_components(
    clean_rows: Sequence[Dict[str, Any]],
    x_field: Optional[str],
    y_field: Optional[str],
    title: str = "",
    subtitle: str = "",
    source_badge: str = "",
) -> Tuple[List[Dict[str, Any]], Optional[str]]:
    """Build a 4-Card KPI Summary Metric Ribbon styled in Oracle Redwood & Google Cloud colors."""
    if not clean_rows or not x_field or not y_field:
        return [], None

    numeric_vals: List[float] = []
    best_row: Optional[Dict[str, Any]] = None
    best_val: Optional[float] = None

    for r in clean_rows:
        v = _coerce_numeric(r.get(y_field))
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            fv = float(v)
            numeric_vals.append(fv)
            if best_val is None or fv > best_val:
                best_val = fv
                best_row = r

    if not numeric_vals or best_row is None:
        return [], None

    total_val = sum(numeric_vals)
    avg_val = total_val / len(numeric_vals)
    top_entity = str(best_row.get(x_field, "Leader"))
    metric_label = y_field.replace("_", " ").title()
    entity_label = x_field.replace("_", " ").title()

    top_share_str = (
        f"{(best_val / total_val * 100.0):.1f}% of total"
        if total_val > 0 and best_val is not None
        else metric_label
    )
    engine_val, _, engine_sub_v09 = _resolve_live_data_engine_card(
        title=title,
        subtitle=subtitle,
        source_badge=source_badge,
        clean_rows=clean_rows,
    )

    kpi_specs = [
        {
            "id": "kpi_leader",
            "tag": f"TOP {entity_label.upper()}",
            "value": top_entity,
            "sub": f"**{_format_metric_number(best_val)}** {metric_label} ({top_share_str})",
            "accent": BRAND_PALETTE["oracle_red"],
            "bg": "#FFF8F6",
            "val_color": BRAND_PALETTE["oracle_bark"],
        },
        {
            "id": "kpi_total",
            "tag": f"TOTAL {metric_label.upper()}",
            "value": _format_metric_number(total_val),
            "sub": f"Combined across **{len(clean_rows)}** {entity_label.lower()}s",
            "accent": BRAND_PALETTE["google_blue"],
            "bg": "#F0F6FF",
            "val_color": BRAND_PALETTE["google_dark_blue"],
        },
        {
            "id": "kpi_avg",
            "tag": f"AVERAGE {metric_label.upper()}",
            "value": _format_metric_number(round(avg_val, 1)),
            "sub": f"Peak: **{_format_metric_number(max(numeric_vals))}** • Min: **{_format_metric_number(min(numeric_vals))}**",
            "accent": BRAND_PALETTE["google_green"],
            "bg": "#F2FBF5",
            "val_color": "#188038",
        },
        {
            "id": "kpi_engine",
            "tag": "LIVE DATA ENGINE",
            "value": engine_val,
            "sub": engine_sub_v09,
            "accent": BRAND_PALETTE["google_yellow"],
            "bg": "#FFFDF0",
            "val_color": "#B06000",
        },
    ]

    comps: List[Dict[str, Any]] = []
    card_ids: List[str] = []

    for spec in kpi_specs:
        cid = spec["id"]
        card_ids.append(f"{cid}_card")
        comps.append(
            build_material_text(
                f"{cid}_tag",
                f"**{spec['tag']}**",
                "caption",
                style={
                    "color": spec["accent"],
                    "fontWeight": "700",
                    "fontSize": "11px",
                    "letterSpacing": "0.6px",
                },
            )
        )
        comps.append(
            build_material_text(
                f"{cid}_val",
                f"**{spec['value']}**",
                "h4",
                style={
                    "color": spec["val_color"],
                    "fontWeight": "700",
                    "marginBlock": "2px",
                },
            )
        )
        comps.append(
            build_material_text(
                f"{cid}_sub",
                spec["sub"],
                "caption",
                style={"color": "#5F6368", "fontSize": "12px"},
            )
        )
        comps.append(
            {
                "id": f"{cid}_col",
                "component": "MaterialColumn",
                "children": [f"{cid}_tag", f"{cid}_val", f"{cid}_sub"],
                "justify": "start",
                "style": {"gap": "2px"},
            }
        )
        comps.append(
            {
                "id": f"{cid}_card",
                "component": "MaterialCard",
                "children": [f"{cid}_col"],
                "appearance": "outlined",
                "weight": 1,
                "style": {
                    "backgroundColor": spec["bg"],
                    "borderTop": f"4px solid {spec['accent']}",
                    "borderRadius": "12px",
                    "padding": "12px 14px",
                    "minWidth": "155px",
                },
            }
        )

    comps.append(
        {
            "id": "kpi_ribbon_row",
            "component": "MaterialRow",
            "children": card_ids,
            "justify": "spaceBetween",
            "align": "stretch",
            "style": {
                "gap": "10px",
                "flexWrap": "wrap",
                "width": "100%",
            },
        }
    )
    return comps, "kpi_ribbon_row"


def _build_branded_highlights_components(
    clean_rows: Sequence[Dict[str, Any]],
    x_field: Optional[str],
    y_field: Optional[str],
    max_highlights: int = 8,
) -> Tuple[List[Dict[str, Any]], Optional[str]]:
    """Build a Google Cloud & Oracle Redwood color-coded Key Findings breakdown card."""
    if not clean_rows or not x_field or not y_field:
        return [], None

    total_y = 0.0
    for r in clean_rows:
        v = _coerce_numeric(r.get(y_field))
        if isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0:
            total_y += float(v)

    comps: List[Dict[str, Any]] = []
    row_ids: List[str] = []

    comps.append(
        build_material_text(
            "hl_card_badge",
            "**KEY FINDINGS & COLOR-THEMED DATA BREAKDOWN**",
            "caption",
            style={
                "color": "#188038",
                "backgroundColor": "#E6F4EA",
                "padding": "4px 10px",
                "borderRadius": "999px",
                "fontWeight": "700",
                "fontSize": "11px",
                "letterSpacing": "0.6px",
                "width": "fit-content",
            },
        )
    )
    comps.append(
        build_material_text(
            "hl_card_title",
            f"Top Ranked {x_field.replace('_', ' ').title()} Breakdown by {y_field.replace('_', ' ').title()}",
            "h5",
            style={
                "color": BRAND_PALETTE["oracle_bark"],
                "fontWeight": "700",
                "marginBottom": "6px",
            },
        )
    )
    row_ids.extend(["hl_card_badge", "hl_card_title"])

    other_cols = [
        k
        for k in clean_rows[0].keys()
        if k not in (x_field, y_field, "PCT_SHARE", "SLICE_LEGEND")
    ][:3]

    for idx, row in enumerate(clean_rows[:max_highlights]):
        accent_hex, soft_bg_hex, dark_text_hex = HIGHLIGHT_ROW_THEMES[
            idx % len(HIGHLIGHT_ROW_THEMES)
        ]
        entity_val = str(row.get(x_field, f"Record {idx + 1}"))
        raw_metric = _coerce_numeric(row.get(y_field))
        metric_str = _format_metric_number(raw_metric)
        pct_str = ""
        if (
            total_y > 0
            and isinstance(raw_metric, (int, float))
            and not isinstance(raw_metric, bool)
            and raw_metric >= 0
        ):
            pct_str = f" ({(float(raw_metric) / total_y * 100.0):.1f}%)"

        extra_details = []
        for oc in other_cols:
            oval = row.get(oc)
            if oval is not None and str(oval).strip() != "":
                extra_details.append(
                    f"{oc.replace('_', ' ').title()}: **{_format_metric_number(oval)}**"
                )
        detail_suffix = f"  •  {' | '.join(extra_details)}" if extra_details else ""

        rank_id = f"hl_rank_{idx}"
        label_id = f"hl_label_{idx}"
        val_id = f"hl_val_{idx}"
        item_row_id = f"hl_row_{idx}"

        comps.append(
            build_material_text(
                rank_id,
                f"**#{idx + 1}**",
                "caption",
                style={
                    "backgroundColor": accent_hex,
                    "color": "#FFFFFF",
                    "padding": "3px 10px",
                    "borderRadius": "999px",
                    "fontWeight": "700",
                    "fontSize": "12px",
                    "whiteSpace": "nowrap",
                },
            )
        )
        comps.append(
            build_material_text(
                label_id,
                f"**{entity_val}**{detail_suffix}",
                "body1",
                weight=1,
                style={
                    "color": BRAND_PALETTE["oracle_bark"],
                    "paddingInline": "10px",
                },
            )
        )
        comps.append(
            build_material_text(
                val_id,
                f"**{metric_str} {y_field.replace('_', ' ').title()}{pct_str}**",
                "body2",
                style={
                    "color": dark_text_hex,
                    "backgroundColor": "#FFFFFF",
                    "border": f"1px solid {accent_hex}",
                    "padding": "4px 12px",
                    "borderRadius": "999px",
                    "fontWeight": "700",
                    "whiteSpace": "nowrap",
                },
            )
        )
        comps.append(
            {
                "id": item_row_id,
                "component": "MaterialRow",
                "children": [rank_id, label_id, val_id],
                "align": "center",
                "justify": "spaceBetween",
                "style": {
                    "backgroundColor": soft_bg_hex,
                    "borderLeft": f"5px solid {accent_hex}",
                    "borderRadius": "10px",
                    "padding": "8px 14px",
                    "marginBottom": "6px",
                    "width": "100%",
                },
            }
        )
        row_ids.append(item_row_id)

    comps.append(
        {
            "id": "hl_col",
            "component": "MaterialColumn",
            "children": row_ids,
            "justify": "start",
            "style": {"gap": "4px", "width": "100%"},
        }
    )
    comps.append(
        {
            "id": "hl_card",
            "component": "MaterialCard",
            "children": ["hl_col"],
            "appearance": "outlined",
            "style": {
                "backgroundColor": "#FFFFFF",
                "borderTop": f"4px solid {BRAND_PALETTE['google_green']}",
                "borderRadius": "14px",
                "padding": "16px 18px",
                "boxShadow": "0 2px 10px rgba(52, 168, 83, 0.08)",
            },
        }
    )
    return comps, "hl_card"


# ============================================================================
# Section 6: Vega-Lite v5 Specification Builder (All 8 Chart Types)
# ============================================================================
def build_vega_lite_spec(
    chart_type: str,
    title: str,
    subtitle: str,
    rows: Sequence[Dict[str, Any]],
    x_field: str,
    y_field: str,
    color_field: Optional[str] = None,
    secondary_y_field: Optional[str] = None,
    x_title: Optional[str] = None,
    y_title: Optional[str] = None,
) -> Dict[str, Any]:
    """Construct a vibrant Vega-Lite v5 specification styled with Oracle Redwood + Google Cloud colors.

    Note: The inner title is omitted from the Vega-Lite spec because the chart
    renders inside a titled `MaterialCard` container managed by Gemini Enterprise.
    """
    del title, subtitle, secondary_y_field
    clean_rows = [
        {k: _coerce_numeric(v) for k, v in row.items()}
        for row in rows
    ]
    ctype = (chart_type or "bar").strip().lower()

    # Ensure every bar or slice gets a vibrant distinct color even if color_field is constant (e.g. TEAM_ABBR='KC')
    effective_color_field = color_field or x_field
    if effective_color_field and clean_rows:
        distinct_colors = {str(r.get(effective_color_field, "")) for r in clean_rows}
        if len(distinct_colors) <= 1 and x_field:
            effective_color_field = x_field

    base_config = {
        "background": "#FFFFFF",
        "font": "Google Sans, Oracle Sans, Roboto, sans-serif",
        "axis": {
            "labelColor": BRAND_PALETTE["oracle_bark"],
            "titleColor": BRAND_PALETTE["google_dark_blue"],
            "gridColor": "#E8F0FE",
            "domainColor": "#C6DAFC",
            "labelFontSize": 12,
            "labelFontWeight": 600,
            "titleFontSize": 13,
            "titleFontWeight": "bold",
        },
        "legend": {
            "labelColor": BRAND_PALETTE["oracle_bark"],
            "titleColor": BRAND_PALETTE["oracle_red"],
            "labelFontSize": 12,
            "titleFontSize": 12,
            "titleFontWeight": "bold",
            "symbolSize": 140,
        },
        "range": {"category": ORACLE_GCP_CHART_SEQUENCE},
        "view": {"stroke": "transparent"},
    }

    if ctype in ("pie", "donut"):
        total_y = sum(
            float(r.get(y_field, 0))
            for r in clean_rows
            if isinstance(r.get(y_field), (int, float))
        )
        pie_rows: List[Dict[str, Any]] = []
        for r in clean_rows:
            item = dict(r)
            raw_v = item.get(y_field, 0)
            num_v = float(raw_v) if isinstance(raw_v, (int, float)) else 0.0
            pct = (num_v / total_y * 100.0) if total_y > 0 else 0.0
            label_base = str(item.get(x_field, ""))
            item["PCT_SHARE"] = f"{pct:.1f}%"
            item["SLICE_LABEL"] = f"{label_base} ({_format_metric_number(raw_v)} • {pct:.1f}%)"
            pie_rows.append(item)

        tooltip_fields = [
            {"field": x_field, "type": "nominal", "title": x_field.replace("_", " ").title()},
            {"field": y_field, "type": "quantitative", "title": y_field.replace("_", " ").title()},
            {"field": "PCT_SHARE", "type": "nominal", "title": "Share (%)"},
        ]

        inner_radius = 55 if ctype == "donut" else 0
        arc_mark: Dict[str, Any] = {
            "type": "arc",
            "innerRadius": inner_radius,
            "stroke": "#FFFFFF",
            "strokeWidth": 2.5,
            "padAngle": 0.015,
            "cornerRadius": 4,
            "tooltip": True,
        }
        return {
            "$schema": "https://vega.github.io/schema/vega-lite/v5.json",
            "data": {"values": pie_rows},
            "mark": arc_mark,
            "encoding": {
                "theta": {
                    "field": y_field,
                    "type": "quantitative",
                    "stack": True,
                    "title": y_title or y_field.replace("_", " ").title(),
                },
                "color": {
                    "field": "SLICE_LABEL",
                    "type": "nominal",
                    "sort": None,
                    "scale": {"range": ORACLE_GCP_CHART_SEQUENCE},
                    "title": x_title or x_field.replace("_", " ").title(),
                },
                "order": {"field": y_field, "type": "quantitative", "sort": "descending"},
                "tooltip": tooltip_fields,
            },
            "config": base_config,
        }

    tooltip_fields = []
    if clean_rows:
        for col_name, sample_val in clean_rows[0].items():
            ftype = "quantitative" if isinstance(sample_val, (int, float)) else "nominal"
            tooltip_fields.append(
                {
                    "field": col_name,
                    "type": ftype,
                    "title": col_name.replace("_", " ").title(),
                }
            )

    if ctype in ("line", "area"):
        mark_def: Dict[str, Any] = {
            "type": ctype,
            "point": {"filled": True, "size": 85, "color": BRAND_PALETTE["oracle_red"]},
            "strokeWidth": 3.5,
            "tooltip": True,
        }
        if ctype == "area":
            mark_def["line"] = {"color": BRAND_PALETTE["oracle_red"], "strokeWidth": 3.5}
            mark_def["color"] = {
                "x1": 1,
                "y1": 1,
                "x2": 1,
                "y2": 0,
                "gradient": "linear",
                "stops": [
                    {"offset": 0, "color": "#FFF8F6"},
                    {"offset": 1, "color": BRAND_PALETTE["oracle_red"]},
                ],
            }
        encoding: Dict[str, Any] = {
            "x": {
                "field": x_field,
                "type": "ordinal",
                "title": x_title or x_field.replace("_", " ").title(),
                "axis": {"labelAngle": 0},
            },
            "y": {
                "field": y_field,
                "type": "quantitative",
                "title": y_title or y_field.replace("_", " ").title(),
                "scale": {"zero": False},
            },
            "tooltip": tooltip_fields,
        }
        if color_field and effective_color_field != x_field:
            encoding["color"] = {
                "field": effective_color_field,
                "type": "nominal",
                "scale": {"range": ORACLE_GCP_CHART_SEQUENCE},
            }
        elif ctype != "area":
            mark_def["color"] = BRAND_PALETTE["google_blue"]

        return {
            "$schema": "https://vega.github.io/schema/vega-lite/v5.json",
            "data": {"values": clean_rows},
            "mark": mark_def,
            "encoding": encoding,
            "config": base_config,
        }

    if ctype == "scatter":
        return {
            "$schema": "https://vega.github.io/schema/vega-lite/v5.json",
            "data": {"values": clean_rows},
            "mark": {"type": "circle", "size": 140, "opacity": 0.9, "tooltip": True},
            "encoding": {
                "x": {
                    "field": x_field,
                    "type": "quantitative",
                    "title": x_title or x_field.replace("_", " ").title(),
                },
                "y": {
                    "field": y_field,
                    "type": "quantitative",
                    "title": y_title or y_field.replace("_", " ").title(),
                },
                "color": {
                    "field": effective_color_field,
                    "type": "nominal",
                    "scale": {"range": ORACLE_GCP_CHART_SEQUENCE},
                },
                "tooltip": tooltip_fields,
            },
            "config": base_config,
        }

    if ctype == "horizontal_bar":
        return {
            "$schema": "https://vega.github.io/schema/vega-lite/v5.json",
            "data": {"values": clean_rows},
            "mark": {"type": "bar", "cornerRadiusEnd": 6, "tooltip": True},
            "encoding": {
                "y": {
                    "field": x_field,
                    "type": "nominal",
                    "sort": "-x",
                    "title": x_title or x_field.replace("_", " ").title(),
                },
                "x": {
                    "field": y_field,
                    "type": "quantitative",
                    "title": y_title or y_field.replace("_", " ").title(),
                },
                "color": {
                    "field": effective_color_field,
                    "type": "nominal",
                    "sort": None,
                    "scale": {"range": ORACLE_GCP_CHART_SEQUENCE},
                    "title": (effective_color_field or x_field).replace("_", " ").title(),
                },
                "tooltip": tooltip_fields,
            },
            "config": base_config,
        }

    # Default: Vibrant Vertical Bar or Grouped Bar Chart with Oracle Redwood + Google Cloud colors
    encoding_bar: Dict[str, Any] = {
        "x": {
            "field": x_field,
            "type": "nominal",
            "sort": "-y",
            "title": x_title or x_field.replace("_", " ").title(),
            "axis": {"labelAngle": -25},
        },
        "y": {
            "field": y_field,
            "type": "quantitative",
            "title": y_title or y_field.replace("_", " ").title(),
        },
        "color": {
            "field": effective_color_field,
            "type": "nominal",
            "sort": None,
            "scale": {"range": ORACLE_GCP_CHART_SEQUENCE},
            "title": (effective_color_field or x_field).replace("_", " ").title(),
        },
        "tooltip": tooltip_fields,
    }
    if ctype == "grouped_bar" and color_field:
        encoding_bar["xOffset"] = {"field": color_field}

    return {
        "$schema": "https://vega.github.io/schema/vega-lite/v5.json",
        "data": {"values": clean_rows},
        "mark": {
            "type": "bar",
            "cornerRadiusTopLeft": 6,
            "cornerRadiusTopRight": 6,
            "tooltip": True,
        },
        "encoding": encoding_bar,
        "config": base_config,
    }


# ============================================================================
# Section 7: Looker Studio RichTable & Discovery Engine Envelope Wrappers
# ============================================================================
def build_rich_table_data(
    rows: Sequence[Dict[str, Any]],
    max_rows: int = 100,
) -> Dict[str, Any]:
    """Build the Looker Studio `RichTable` data payload (`schema`, `data`, `spec`) for `updateDataModel`."""
    sliced = list(rows[:max_rows])
    if not sliced:
        return {"schema": [], "data": [], "spec": {}}

    col_keys = list(sliced[0].keys())
    schema_meta = []
    coerced_rows = []

    for r in sliced:
        coerced_item = {k: _coerce_numeric(r.get(k)) for k in col_keys}
        coerced_rows.append(coerced_item)

    for k in col_keys:
        col_type = "STRING"
        for item in coerced_rows:
            val = item.get(k)
            if val is not None:
                if isinstance(val, float):
                    col_type = "DOUBLE"
                elif isinstance(val, int) and not isinstance(val, bool):
                    col_type = "LONG"
                break
        schema_meta.append(
            {
                "name": k,
                "type": col_type,
                "dataType": col_type,
            }
        )

    return {
        "schema": schema_meta,
        "data": coerced_rows,
        "spec": {},  # Strictly required empty dict per Gemini Enterprise RichTable spec
    }


def build_rich_table_component(
    comp_id: str,
    data_path: str = "/tableData",
) -> Dict[str, Any]:
    """Build a Gemini Enterprise Looker Studio `RichTable` component bound to `data_path`."""
    return {
        "id": comp_id,
        "component": "RichTable",
        "tableData": {"path": data_path},
    }


def wrap_a2ui_message_envelope(msg: Dict[str, Any]) -> str:
    """Wrap a single A2UI message in the `<a2a_datapart_json>` envelope expected by Discovery Engine."""
    wrapped_payload = {
        "data": msg,
        "metadata": {
            "mimeType": "application/json+a2ui",
        },
    }
    return f"<a2a_datapart_json>{json.dumps(wrapped_payload)}</a2a_datapart_json>"


# ============================================================================
# Section 8: Production A2UI v0.8 Wire Builders (`beginRendering` + `surfaceUpdate`)
# ============================================================================
def _escape_html_text(val: Any) -> str:
    """Safely escape text for compact HTML inside A2UI Text components."""
    s = str(val if val is not None else "")
    return (
        s.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def _build_v08_cobranded_header_card(
    sid: str,
    title: str,
    subtitle: str,
    narrative_summary: str,
    source_badge: str = "",
) -> Tuple[List[Dict[str, Any]], str]:
    """Build an ungated A2UI v0.8 Co-Branded Oracle × Google Cloud × Gemini Enterprise Header Card."""
    del source_badge
    clean_sub_raw = (subtitle or "").strip()
    if "Vertex AI Agent Engine" in clean_sub_raw and "Autonomous Database" in clean_sub_raw:
        clean_sub_raw = ""
    else:
        clean_sub_raw = re.sub(r"\s*\([A-Z0-9_]+_APP\)", "", clean_sub_raw)
    if "Oracle Redwood and Google Cloud" in (narrative_summary or ""):
        narrative_summary = narrative_summary.replace(
            "Oracle Redwood and Google Cloud.",
            "Oracle on Google Cloud",
        ).replace(
            "Oracle Redwood and Google Cloud",
            "Oracle on Google Cloud",
        )

    clean_title = _escape_html_text(_sanitize_text_for_usage_hint(title, "h3"))
    clean_sub = _escape_html_text(_sanitize_text_for_usage_hint(clean_sub_raw, "body1"))
    clean_narrative = _escape_html_text(narrative_summary)

    sub_html = f'<br><font color="#312D2A" size="2"><b>{clean_sub}</b></font>' if clean_sub else ""

    # Compact single-line HTML tables preserved by standard HTML sanitizers
    hdr_html = (
        '<table width="100%" cellspacing="2" cellpadding="0" border="0">'
        "<tr>"
        '<td bgcolor="#C74634" height="6" width="20%"></td>'
        '<td bgcolor="#4285F4" height="6" width="20%"></td>'
        '<td bgcolor="#EA4335" height="6" width="20%"></td>'
        '<td bgcolor="#FBBC04" height="6" width="20%"></td>'
        '<td bgcolor="#34A853" height="6" width="20%"></td>'
        "</tr>"
        "</table>"
        '<table width="100%" cellspacing="0" cellpadding="10" border="0" bgcolor="#F8FAFF">'
        '<tr valign="middle">'
        f'<td bgcolor="#FFF1EE" align="left" width="40%"><img src="{ORACLE_LOGO_URL}" height="28" alt="Oracle"></td>'
        '<td bgcolor="#FFFFFF" align="center" width="6%"><font color="#5F6368" size="4"><b>&times;</b></font></td>'
        f'<td bgcolor="#F0F6FF" align="right" width="54%"><img src="{GOOGLE_CLOUD_LOGO_URL}" height="56" width="171" alt="Google Cloud">&nbsp;&nbsp;<img src="{GEMINI_ENTERPRISE_LOGO_URL}" height="24" alt="Gemini Enterprise"></td>'
        "</tr>"
        "</table>"
        '<table width="100%" cellspacing="0" cellpadding="10" border="0">'
        f'<tr bgcolor="#FFFFFF"><td><font color="#1A73E8" size="4"><b>{clean_title}</b></font>{sub_html}</td></tr>'
        f'<tr bgcolor="#F0F6FF"><td><font color="#174EA6" size="2">{clean_narrative}</font></td></tr>'
        "</table>"
    )

    text_id = f"c_{sid}_hdr_text"
    card_id = f"c_{sid}_hdr_card"
    comps = [
        {
            "id": text_id,
            "component": {
                "Text": {
                    "text": {"literalString": hdr_html},
                }
            },
        },
        {
            "id": card_id,
            "component": {
                "Card": {
                    "child": text_id,
                }
            },
        },
    ]
    return comps, card_id


def _build_v08_kpi_ribbon(
    sid: str,
    clean_rows: Sequence[Dict[str, Any]],
    x_field: Optional[str],
    y_field: Optional[str],
    title: str = "",
    subtitle: str = "",
    source_badge: str = "",
) -> Tuple[List[Dict[str, Any]], Optional[str]]:
    """Build a 4-Card KPI Summary Metric Ribbon in A2UI v0.8 (`Row` of 4 weighted `Card`s)."""
    if not clean_rows or not x_field or not y_field:
        return [], None

    numeric_vals: List[float] = []
    best_row: Optional[Dict[str, Any]] = None
    best_val: Optional[float] = None

    for r in clean_rows:
        v = _coerce_numeric(r.get(y_field))
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            fv = float(v)
            numeric_vals.append(fv)
            if best_val is None or fv > best_val:
                best_val = fv
                best_row = r

    if not numeric_vals or best_row is None:
        return [], None

    total_val = sum(numeric_vals)
    avg_val = total_val / len(numeric_vals)
    top_entity = _escape_html_text(best_row.get(x_field, "Leader"))
    metric_label = _escape_html_text(y_field.replace("_", " ").title())
    entity_label = _escape_html_text(x_field.replace("_", " ").title())
    top_share_str = (
        f"{(best_val / total_val * 100.0):.1f}% of total"
        if total_val > 0 and best_val is not None
        else metric_label
    )
    engine_val, engine_sub_v08, _ = _resolve_live_data_engine_card(
        title=title,
        subtitle=subtitle,
        source_badge=source_badge,
        clean_rows=clean_rows,
    )

    kpi_items = [
        (
            "leader",
            f"TOP {entity_label.upper()}",
            top_entity,
            f"{_format_metric_number(best_val)} {metric_label} ({top_share_str})",
            "#C74634",
            "#FFF8F6",
            "#A50E0E",
        ),
        (
            "total",
            f"TOTAL {metric_label.upper()}",
            _format_metric_number(total_val),
            f"Combined across {len(clean_rows)} {entity_label.lower()}s",
            "#4285F4",
            "#F0F6FF",
            "#1A73E8",
        ),
        (
            "avg",
            f"AVERAGE {metric_label.upper()}",
            _format_metric_number(round(avg_val, 1)),
            f"Peak: {_format_metric_number(max(numeric_vals))} | Min: {_format_metric_number(min(numeric_vals))}",
            "#34A853",
            "#F2FBF5",
            "#188038",
        ),
        (
            "engine",
            "LIVE DATA ENGINE",
            engine_val,
            engine_sub_v08,
            "#E37400",
            "#FFFDF0",
            "#B06000",
        ),
    ]

    comps: List[Dict[str, Any]] = []
    card_ids: List[str] = []

    for key, tag, val_str, sub_str, accent_hex, bg_hex, val_hex in kpi_items:
        txt_id = f"c_{sid}_kpi_{key}_txt"
        crd_id = f"c_{sid}_kpi_{key}_card"
        card_ids.append(crd_id)
        kpi_html = (
            '<table width="100%" cellspacing="0" cellpadding="8" border="0">'
            f'<tr bgcolor="{accent_hex}"><td><font color="#FFFFFF" size="1"><b>{tag}</b></font></td></tr>'
            f'<tr bgcolor="{bg_hex}"><td><font color="{val_hex}" size="4"><b>{val_str}</b></font><br><font color="#312D2A" size="2">{sub_str}</font></td></tr>'
            "</table>"
        )
        comps.append(
            {
                "id": txt_id,
                "component": {
                    "Text": {
                        "text": {"literalString": kpi_html},
                    }
                },
            }
        )
        comps.append(
            {
                "id": crd_id,
                "weight": 1,
                "component": {
                    "Card": {
                        "child": txt_id,
                    }
                },
            }
        )

    row_id = f"c_{sid}_kpi_row"
    comps.append(
        {
            "id": row_id,
            "component": {
                "Row": {
                    "children": {"explicitList": card_ids},
                    "alignment": "stretch",
                    "distribution": "spaceBetween",
                }
            },
        }
    )
    return comps, row_id


def _build_v08_highlights_card(
    sid: str,
    clean_rows: Sequence[Dict[str, Any]],
    x_field: Optional[str],
    y_field: Optional[str],
    max_highlights: int = 8,
) -> Tuple[List[Dict[str, Any]], Optional[str]]:
    """Build a Google Cloud & Oracle Redwood color-coded Key Findings breakdown card in A2UI v0.8."""
    if not clean_rows or not x_field or not y_field:
        return [], None

    total_y = 0.0
    for r in clean_rows:
        v = _coerce_numeric(r.get(y_field))
        if isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0:
            total_y += float(v)

    other_cols = [
        k
        for k in clean_rows[0].keys()
        if k not in (x_field, y_field, "PCT_SHARE", "SLICE_LABEL", "SLICE_LEGEND")
    ][:2]

    entity_title = _escape_html_text(x_field.replace("_", " ").title())
    metric_title = _escape_html_text(y_field.replace("_", " ").title())

    rows_html_parts: List[str] = [
        '<table width="100%" cellspacing="0" cellpadding="8" border="0">',
        f'<tr bgcolor="#E6F4EA"><td colspan="4"><font color="#188038" size="2"><b>KEY FINDINGS &amp; COLOR-THEMED DATA BREAKDOWN — TOP {entity_title.upper()} BY {metric_title.upper()}</b></font></td></tr>',
        f'<tr bgcolor="#312D2A"><th align="center" width="10%"><font color="#FFFFFF" size="2">Rank</font></th><th align="left" width="46%"><font color="#FFFFFF" size="2">{entity_title}</font></th><th align="right" width="24%"><font color="#FFFFFF" size="2">{metric_title}</font></th><th align="right" width="20%"><font color="#FFFFFF" size="2">Share (%)</font></th></tr>',
    ]

    for idx, row in enumerate(clean_rows[:max_highlights]):
        accent_hex, soft_bg_hex, dark_text_hex = HIGHLIGHT_ROW_THEMES[
            idx % len(HIGHLIGHT_ROW_THEMES)
        ]
        entity_val = _escape_html_text(row.get(x_field, f"Record {idx + 1}"))
        raw_metric = _coerce_numeric(row.get(y_field))
        metric_str = _escape_html_text(_format_metric_number(raw_metric))
        pct_str = "—"
        if (
            total_y > 0
            and isinstance(raw_metric, (int, float))
            and not isinstance(raw_metric, bool)
            and raw_metric >= 0
        ):
            pct_str = f"{(float(raw_metric) / total_y * 100.0):.1f}%"

        extra_details = []
        for oc in other_cols:
            oval = row.get(oc)
            if oval is not None and str(oval).strip() != "":
                extra_details.append(
                    f"{_escape_html_text(oc.replace('_', ' ').title())}: <b>{_escape_html_text(_format_metric_number(oval))}</b>"
                )
        detail_suffix = (
            f"<br><font color=\"#5F6368\" size=\"1\">{' &bull; '.join(extra_details)}</font>"
            if extra_details
            else ""
        )

        rows_html_parts.append(
            f'<tr bgcolor="{soft_bg_hex}">'
            f'<td bgcolor="{accent_hex}" align="center"><font color="#FFFFFF" size="2"><b>#{idx + 1}</b></font></td>'
            f'<td align="left"><font color="#312D2A" size="2"><b>{entity_val}</b></font>{detail_suffix}</td>'
            f'<td align="right"><font color="{dark_text_hex}" size="2"><b>{metric_str}</b></font></td>'
            f'<td align="right"><font color="{accent_hex}" size="2"><b>{pct_str}</b></font></td>'
            "</tr>"
        )

    rows_html_parts.append("</table>")
    hl_html = "".join(rows_html_parts)

    txt_id = f"c_{sid}_hl_txt"
    card_id = f"c_{sid}_hl_card"
    comps = [
        {
            "id": txt_id,
            "component": {
                "Text": {
                    "text": {"literalString": hl_html},
                }
            },
        },
        {
            "id": card_id,
            "component": {
                "Card": {
                    "child": txt_id,
                }
            },
        },
    ]
    return comps, card_id


def _build_v08_data_grid_payload(
    rows: Sequence[Dict[str, Any]],
    max_rows: int = 100,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Build coerced `rowData` and `schema` (`fields`) for `<ucs-a2ui-data-grid>` in A2UI v0.8."""
    sliced = list(rows[:max_rows])
    if not sliced:
        return [], {"fields": []}

    col_keys = list(sliced[0].keys())
    coerced_rows: List[Dict[str, Any]] = []
    for r in sliced:
        coerced_rows.append({k: _coerce_numeric(r.get(k)) for k in col_keys})

    fields: List[Dict[str, Any]] = []
    for k in col_keys:
        col_type = "string"
        for item in coerced_rows:
            val = item.get(k)
            if val is not None:
                if isinstance(val, float):
                    col_type = "float"
                elif isinstance(val, int) and not isinstance(val, bool):
                    col_type = "integer"
                break
        fields.append(
            {
                "name": k,
                "type": col_type,
                "displayName": k.replace("_", " ").title(),
            }
        )

    return coerced_rows, {"fields": fields}


def build_v08_analytics_messages(
    sid: str,
    title: str,
    subtitle: str,
    narrative_summary: str,
    clean_rows: Sequence[Dict[str, Any]],
    chart_type: str = "bar",
    x_field: Optional[str] = None,
    y_field: Optional[str] = None,
    color_field: Optional[str] = None,
    source_badge: str = "Oracle AI Database 26ai • Google Cloud GEAP",
    vega_spec: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """Build ungated A2UI v0.8 messages (`beginRendering` + `surfaceUpdate`) for Gemini Enterprise."""
    del color_field
    v08_comps: List[Dict[str, Any]] = []
    root_children: List[str] = []

    # 1. Co-Branded Oracle × Google Cloud × Gemini Enterprise Header Card
    hdr_comps, hdr_card_id = _build_v08_cobranded_header_card(
        sid=sid,
        title=title,
        subtitle=subtitle,
        narrative_summary=narrative_summary,
        source_badge=source_badge,
    )
    v08_comps.extend(hdr_comps)
    root_children.append(hdr_card_id)

    # 2. 4-Card KPI Summary Ribbon
    kpi_comps, kpi_row_id = _build_v08_kpi_ribbon(
        sid,
        clean_rows,
        x_field,
        y_field,
        title=title,
        subtitle=subtitle,
        source_badge=source_badge,
    )
    if kpi_comps and kpi_row_id:
        v08_comps.extend(kpi_comps)
        root_children.append(kpi_row_id)

    # 3. Interactive VegaChart Card
    if vega_spec:
        chart_height = (
            max(320, min(520, len(clean_rows) * 30))
            if chart_type == "horizontal_bar"
            else 360
        )
        chart_hdr_id = f"c_{sid}_chart_hdr"
        vega_id = f"c_{sid}_vega_chart"
        chart_col_id = f"c_{sid}_chart_col"
        chart_card_id = f"c_{sid}_chart_card"
        ctype_label = _escape_html_text(chart_type.replace("_", " ").upper())

        chart_hdr_html = (
            '<table width="100%" cellspacing="0" cellpadding="8" border="0">'
            f'<tr bgcolor="#E8F0FE"><td><font color="#1A73E8" size="2"><b>VIBRANT {ctype_label} CHART &bull; ORACLE REDWOOD &amp; GOOGLE CLOUD PALETTE</b></font></td></tr>'
            "</table>"
        )
        v08_comps.extend(
            [
                {
                    "id": chart_hdr_id,
                    "component": {
                        "Text": {
                            "text": {"literalString": chart_hdr_html},
                        }
                    },
                },
                {
                    "id": vega_id,
                    "component": {
                        "VegaChart": {
                            "spec": vega_spec,
                            "height": chart_height,
                        }
                    },
                },
                {
                    "id": chart_col_id,
                    "component": {
                        "Column": {
                            "children": {"explicitList": [chart_hdr_id, vega_id]},
                            "distribution": "start",
                            "alignment": "stretch",
                        }
                    },
                },
                {
                    "id": chart_card_id,
                    "component": {
                        "Card": {
                            "child": chart_col_id,
                        }
                    },
                },
            ]
        )
        root_children.append(chart_card_id)

    # 4. Color-Themed Ranked Data Breakdown Card
    hl_comps, hl_card_id = _build_v08_highlights_card(sid, clean_rows, x_field, y_field)
    if hl_comps and hl_card_id:
        v08_comps.extend(hl_comps)
        root_children.append(hl_card_id)

    # 5. Interactive Sortable Google Cloud DataGrid Card
    if clean_rows:
        coerced_rows, grid_schema = _build_v08_data_grid_payload(clean_rows)
        grid_hdr_id = f"c_{sid}_grid_hdr"
        grid_id = f"c_{sid}_data_grid"
        grid_col_id = f"c_{sid}_grid_col"
        grid_card_id = f"c_{sid}_grid_card"

        grid_hdr_html = (
            '<table width="100%" cellspacing="0" cellpadding="8" border="0">'
            f'<tr bgcolor="#FEF7E0"><td><font color="#B06000" size="2"><b>GOOGLE CLOUD INTERACTIVE DATAGRID &bull; {len(coerced_rows)} VERIFIED RECORDS (CLICK COLUMN HEADERS TO SORT)</b></font></td></tr>'
            "</table>"
        )
        v08_comps.extend(
            [
                {
                    "id": grid_hdr_id,
                    "component": {
                        "Text": {
                            "text": {"literalString": grid_hdr_html},
                        }
                    },
                },
                {
                    "id": grid_id,
                    "component": {
                        "DataGrid": {
                            "rowData": coerced_rows,
                            "schema": grid_schema,
                            "maxHeight": 340,
                        }
                    },
                },
                {
                    "id": grid_col_id,
                    "component": {
                        "Column": {
                            "children": {"explicitList": [grid_hdr_id, grid_id]},
                            "distribution": "start",
                            "alignment": "stretch",
                        }
                    },
                },
                {
                    "id": grid_card_id,
                    "component": {
                        "Card": {
                            "child": grid_col_id,
                        }
                    },
                },
            ]
        )
        root_children.append(grid_card_id)

    root_id = f"c_{sid}_root"
    v08_comps.append(
        {
            "id": root_id,
            "component": {
                "Column": {
                    "children": {"explicitList": root_children},
                    "distribution": "start",
                    "alignment": "stretch",
                }
            },
        }
    )

    return [
        {
            "beginRendering": {
                "surfaceId": sid,
                "root": root_id,
                "styles": {
                    "font": "Google Sans, Roboto, sans-serif",
                    "primaryColor": BRAND_PALETTE["google_dark_blue"],
                },
            }
        },
        {
            "surfaceUpdate": {
                "surfaceId": sid,
                "components": v08_comps,
            }
        },
    ]


def build_v08_executive_banner_messages(
    sid: str,
    title: str,
    subtitle: str,
    narrative_summary: str,
    source_badge: str = "Oracle AI Database 26ai • Google Cloud Vertex AI",
) -> List[Dict[str, Any]]:
    """Build ungated A2UI v0.8 messages (`beginRendering` + `surfaceUpdate`) for the Co-Branded Executive Banner."""
    hdr_comps, hdr_card_id = _build_v08_cobranded_header_card(
        sid=sid,
        title=title,
        subtitle=subtitle,
        narrative_summary=narrative_summary,
        source_badge=source_badge,
    )
    root_id = f"c_{sid}_root"
    v08_comps = list(hdr_comps)
    v08_comps.append(
        {
            "id": root_id,
            "component": {
                "Column": {
                    "children": {"explicitList": [hdr_card_id]},
                    "distribution": "start",
                    "alignment": "stretch",
                }
            },
        }
    )
    return [
        {
            "beginRendering": {
                "surfaceId": sid,
                "root": root_id,
                "styles": {
                    "font": "Google Sans, Roboto, sans-serif",
                    "primaryColor": BRAND_PALETTE["google_dark_blue"],
                },
            }
        },
        {
            "surfaceUpdate": {
                "surfaceId": sid,
                "components": v08_comps,
            }
        },
    ]


def build_v08_dml_mutation_messages(
    sid: str,
    title: str,
    subtitle: str,
    narrative_summary: str,
    source_badge: str,
    diff_rows: Sequence[Dict[str, Any]],
    audit_table_label: str = "ORACLE_AUDIT_LOG",
) -> List[Dict[str, Any]]:
    """Build ungated A2UI v0.8 messages (`beginRendering` + `surfaceUpdate`) for DML transaction receipts."""
    hdr_comps, hdr_card_id = _build_v08_cobranded_header_card(
        sid=sid,
        title=title,
        subtitle=subtitle,
        narrative_summary=narrative_summary,
        source_badge=source_badge,
    )
    v08_comps: List[Dict[str, Any]] = list(hdr_comps)
    root_children: List[str] = [hdr_card_id]

    if diff_rows:
        coerced_rows, grid_schema = _build_v08_data_grid_payload(diff_rows)
        diff_hdr_id = f"c_{sid}_diff_hdr"
        diff_grid_id = f"c_{sid}_diff_grid"
        diff_col_id = f"c_{sid}_diff_col"
        diff_card_id = f"c_{sid}_diff_card"
        clean_audit_lbl = _escape_html_text(audit_table_label)
        diff_hdr_html = (
            '<table width="100%" cellspacing="0" cellpadding="8" border="0">'
            f'<tr bgcolor="#E6F4EA"><td><font color="#188038" size="2"><b>BEFORE VS. AFTER FIELD AUDIT TRAIL ({clean_audit_lbl})</b></font></td></tr>'
            "</table>"
        )
        v08_comps.extend(
            [
                {
                    "id": diff_hdr_id,
                    "component": {
                        "Text": {
                            "text": {"literalString": diff_hdr_html},
                        }
                    },
                },
                {
                    "id": diff_grid_id,
                    "component": {
                        "DataGrid": {
                            "rowData": coerced_rows,
                            "schema": grid_schema,
                            "maxHeight": 260,
                        }
                    },
                },
                {
                    "id": diff_col_id,
                    "component": {
                        "Column": {
                            "children": {"explicitList": [diff_hdr_id, diff_grid_id]},
                            "distribution": "start",
                            "alignment": "stretch",
                        }
                    },
                },
                {
                    "id": diff_card_id,
                    "component": {
                        "Card": {
                            "child": diff_col_id,
                        }
                    },
                },
            ]
        )
        root_children.append(diff_card_id)

    root_id = f"c_{sid}_root"
    v08_comps.append(
        {
            "id": root_id,
            "component": {
                "Column": {
                    "children": {"explicitList": root_children},
                    "distribution": "start",
                    "alignment": "stretch",
                }
            },
        }
    )
    return [
        {
            "beginRendering": {
                "surfaceId": sid,
                "root": root_id,
                "styles": {
                    "font": "Google Sans, Roboto, sans-serif",
                    "primaryColor": BRAND_PALETTE["oracle_red"],
                },
            }
        },
        {
            "surfaceUpdate": {
                "surfaceId": sid,
                "components": v08_comps,
            }
        },
    ]


# ============================================================================
# Section 9: Top-Level Surface Builders (Analytics, Executive Banner, DML)
# ============================================================================
def build_analytics_a2ui_dashboard(
    title: str,
    subtitle: str,
    narrative_summary: str,
    rows: Sequence[Dict[str, Any]],
    chart_type: str = "bar",
    x_field: Optional[str] = None,
    y_field: Optional[str] = None,
    color_field: Optional[str] = None,
    source_badge: str = "Oracle AI Database 26ai • Google Cloud GEAP",
    use_canvas: bool = False,
    surface_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Build a complete, schema-validated A2UI v0.9 surface with Co-Branded Logos, KPIs, VegaChart, Colored Highlights & RichTable."""
    sid = surface_id or f"nfl-oracle-surface-{uuid.uuid4().hex[:8]}"
    clean_rows = list(rows)

    # Auto-detect x_field (first nominal column) and y_field (first numeric column) if not specified
    if clean_rows and (not x_field or not y_field):
        sample = {k: _coerce_numeric(v) for k, v in clean_rows[0].items()}
        str_cols = [k for k, v in sample.items() if isinstance(v, str)]
        num_cols = [
            k
            for k, v in sample.items()
            if isinstance(v, (int, float)) and not isinstance(v, bool)
        ]
        x_field = x_field or (str_cols[0] if str_cols else list(sample.keys())[0])
        y_field = y_field or (num_cols[0] if num_cols else list(sample.keys())[-1])

    components: List[Dict[str, Any]] = []
    child_ids: List[str] = []
    data_model_root: Dict[str, Any] = {}

    # 1. Co-Branded Oracle × Google Cloud × Gemini Enterprise Header Card (Logos at top of chat)
    hdr_comps, hdr_card_id = _build_cobranded_header_components(
        prefix="hdr",
        title=title,
        subtitle=subtitle,
        narrative_summary=narrative_summary,
        source_badge=source_badge,
    )
    components.extend(hdr_comps)
    child_ids.append(hdr_card_id)

    # 2. 4-Card KPI Summary Ribbon (Oracle Red, Google Blue, Google Green, Google Yellow)
    kpi_comps, kpi_row_id = _build_kpi_ribbon_components(
        clean_rows,
        x_field,
        y_field,
        title=title,
        subtitle=subtitle,
        source_badge=source_badge,
    )
    if kpi_comps and kpi_row_id:
        components.extend(kpi_comps)
        child_ids.append(kpi_row_id)

    # 3. Vega-Lite Interactive Chart bound via `/chartSpec` in updateDataModel
    if clean_rows and x_field and y_field:
        vega_spec = build_vega_lite_spec(
            chart_type=chart_type,
            title=title,
            subtitle=subtitle,
            rows=clean_rows,
            x_field=x_field,
            y_field=y_field,
            color_field=color_field,
        )
        data_model_root["chartSpec"] = vega_spec
        chart_height = (
            max(320, min(520, len(clean_rows) * 30))
            if chart_type == "horizontal_bar"
            else 360
        )
        components.append(
            build_material_text(
                "chart_badge",
                f"**VIBRANT {chart_type.replace('_', ' ').upper()} CHART**  •  ORACLE REDWOOD & GOOGLE CLOUD PALETTE",
                "caption",
                style={
                    "color": BRAND_PALETTE["google_dark_blue"],
                    "backgroundColor": "#E8F0FE",
                    "padding": "4px 10px",
                    "borderRadius": "999px",
                    "fontWeight": "700",
                    "fontSize": "11px",
                    "letterSpacing": "0.6px",
                    "width": "fit-content",
                },
            )
        )
        components.append(
            {
                "id": "main_vega_chart",
                "component": "VegaChart",
                "spec": {"path": "/chartSpec"},
                "height": chart_height,
            }
        )
        components.append(
            {
                "id": "chart_col",
                "component": "MaterialColumn",
                "children": ["chart_badge", "main_vega_chart"],
                "justify": "start",
                "style": {"gap": "8px", "width": "100%"},
            }
        )
        components.append(
            {
                "id": "chart_card",
                "component": "MaterialCard",
                "children": ["chart_col"],
                "appearance": "outlined",
                "style": {
                    "backgroundColor": "#FFFFFF",
                    "borderTop": f"4px solid {BRAND_PALETTE['google_blue']}",
                    "borderRadius": "14px",
                    "padding": "16px 18px",
                    "boxShadow": "0 2px 12px rgba(66, 133, 244, 0.08)",
                },
            }
        )
        child_ids.append("chart_card")

    # 4. Brand-Colored Key Findings & Ranked Data Breakdown Card
    hl_comps, hl_card_id = _build_branded_highlights_components(
        clean_rows, x_field, y_field
    )
    if hl_comps and hl_card_id:
        components.extend(hl_comps)
        child_ids.append(hl_card_id)

    # 5. Looker Studio RichTable Interactive Data Grid bound via `/tableData` in updateDataModel
    if clean_rows:
        data_model_root["tableData"] = build_rich_table_data(clean_rows)
        components.append(
            build_material_text(
                "tbl_badge",
                "**GOOGLE CLOUD LOOKER STUDIO RICHTABLE**  •  SORTABLE & FILTERABLE",
                "caption",
                style={
                    "color": "#B06000",
                    "backgroundColor": "#FEF7E0",
                    "padding": "4px 10px",
                    "borderRadius": "999px",
                    "fontWeight": "700",
                    "fontSize": "11px",
                    "letterSpacing": "0.6px",
                    "width": "fit-content",
                },
            )
        )
        components.append(
            build_material_text(
                "tbl_heading",
                f"Complete Interactive Dataset ({len(clean_rows)} verified records)",
                "h5",
                style={
                    "color": BRAND_PALETTE["oracle_bark"],
                    "fontWeight": "700",
                    "marginBottom": "4px",
                },
            )
        )
        components.append(build_rich_table_component("main_rich_table", "/tableData"))
        components.append(
            {
                "id": "tbl_col",
                "component": "MaterialColumn",
                "children": ["tbl_badge", "tbl_heading", "main_rich_table"],
                "justify": "start",
                "style": {"gap": "6px", "width": "100%"},
            }
        )
        components.append(
            {
                "id": "tbl_card",
                "component": "MaterialCard",
                "children": ["tbl_col"],
                "appearance": "outlined",
                "style": {
                    "backgroundColor": "#FFFFFF",
                    "borderTop": f"4px solid {BRAND_PALETTE['google_yellow']}",
                    "borderRadius": "14px",
                    "padding": "16px 18px",
                },
            }
        )
        child_ids.append("tbl_card")

    # 6. Root Layout (Canvas wraps a single MaterialColumn per strict GE A2UI rules)
    if use_canvas:
        components.append(
            {
                "id": "canvas_inner_col",
                "component": "MaterialColumn",
                "children": child_ids,
                "justify": "start",
                "style": {"gap": "14px", "width": "100%"},
            }
        )
        components.append(
            {
                "id": "root",
                "component": "Canvas",
                "cardTitle": _sanitize_text_for_usage_hint(title, "h4"),
                "cardDescription": _sanitize_text_for_usage_hint(subtitle, "body2"),
                "autoOpen": True,
                "children": ["canvas_inner_col"],
            }
        )
    else:
        components.append(
            {
                "id": "root",
                "component": "MaterialColumn",
                "children": child_ids,
                "justify": "start",
                "style": {"gap": "14px", "width": "100%"},
            }
        )

    messages: List[Dict[str, Any]] = [
        {
            "version": "v0.9",
            "createSurface": {
                "surfaceId": sid,
                "catalogId": GEMINI_ENTERPRISE_A2UI_CATALOG_URI,
                "theme": {
                    "primaryColor": BRAND_PALETTE["google_dark_blue"],
                    "iconUrl": ORACLE_BADGE_ICON_URL,
                    "agentDisplayName": "Oracle AI Database 26ai × Google Cloud Gemini Enterprise",
                },
            },
        },
    ]
    if data_model_root:
        messages.append(
            {
                "version": "v0.9",
                "updateDataModel": {
                    "surfaceId": sid,
                    "path": "/",
                    "value": data_model_root,
                },
            }
        )
    messages.append(
        {
            "version": "v0.9",
            "updateComponents": {
                "surfaceId": sid,
                "components": components,
            },
        }
    )

    v08_messages = build_v08_analytics_messages(
        sid=sid,
        title=title,
        subtitle=subtitle,
        narrative_summary=narrative_summary,
        clean_rows=clean_rows,
        chart_type=chart_type,
        x_field=x_field,
        y_field=y_field,
        color_field=color_field,
        source_badge=source_badge,
        vega_spec=data_model_root.get("chartSpec"),
    )

    jsonl_payload = "\n".join(json.dumps(m) for m in messages)
    return {
        "surface_id": sid,
        "catalog_id": GEMINI_ENTERPRISE_A2UI_CATALOG_URI,
        "messages": messages,
        "v08_messages": v08_messages,
        "data_model": data_model_root,
        "jsonl": jsonl_payload,
        "datapart_wrapped": "".join(wrap_a2ui_message_envelope(m) for m in messages),
        "v08_datapart_wrapped": "".join(
            wrap_a2ui_message_envelope(m) for m in v08_messages
        ),
    }


def build_cobranded_executive_banner_a2ui(
    title: Optional[str] = None,
    subtitle: str = "",
    narrative_summary: str = "Live conversational analytics and governed data operations powered by Oracle on Google Cloud",
    surface_id: Optional[str] = None,
    context_text: str = "",
    schema: Optional[str] = None,
) -> Dict[str, Any]:
    """Build a standalone Co-Branded Oracle × Google Cloud Executive Header Banner surface for non-chart turns."""
    sid = surface_id or f"nfl-oracle-banner-{uuid.uuid4().hex[:8]}"
    if (
        not title
        or "Oracle AI Database 26ai × Google Cloud NFL Intelligence" in title
        or "Oracle AI Database 26ai × Google Cloud Gemini Enterprise" in title
    ):
        _, _, resolved_title = resolve_banner_database_and_industry(
            context_text=f"{title or ''} {subtitle or ''} {context_text or ''}",
            schema=schema,
        )
        title = resolved_title

    hdr_comps, hdr_card_id = _build_cobranded_header_components(
        prefix="exec_hdr",
        title=title,
        subtitle=subtitle,
        narrative_summary=narrative_summary,
    )
    components = list(hdr_comps)
    components.append(
        {
            "id": "root",
            "component": "MaterialColumn",
            "children": [hdr_card_id],
            "justify": "start",
            "style": {"gap": "12px", "width": "100%"},
        }
    )
    messages: List[Dict[str, Any]] = [
        {
            "version": "v0.9",
            "createSurface": {
                "surfaceId": sid,
                "catalogId": GEMINI_ENTERPRISE_A2UI_CATALOG_URI,
                "theme": {
                    "primaryColor": BRAND_PALETTE["google_dark_blue"],
                    "iconUrl": ORACLE_BADGE_ICON_URL,
                    "agentDisplayName": "Oracle AI Database 26ai × Google Cloud Gemini Enterprise",
                },
            },
        },
        {
            "version": "v0.9",
            "updateDataModel": {
                "surfaceId": sid,
                "path": "/",
                "value": {
                    "brand": "Oracle AI Database 26ai × Google Cloud Gemini Enterprise",
                    "title": title,
                },
            },
        },
        {
            "version": "v0.9",
            "updateComponents": {
                "surfaceId": sid,
                "components": components,
            },
        },
    ]
    v08_messages = build_v08_executive_banner_messages(
        sid=sid,
        title=title,
        subtitle=subtitle,
        narrative_summary=narrative_summary,
    )
    return {
        "surface_id": sid,
        "catalog_id": GEMINI_ENTERPRISE_A2UI_CATALOG_URI,
        "messages": messages,
        "v08_messages": v08_messages,
        "jsonl": "\n".join(json.dumps(m) for m in messages),
        "datapart_wrapped": "".join(wrap_a2ui_message_envelope(m) for m in messages),
        "v08_datapart_wrapped": "".join(
            wrap_a2ui_message_envelope(m) for m in v08_messages
        ),
    }


def build_dml_mutation_a2ui_card(
    mutation_result: Dict[str, Any],
    surface_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Build an Oracle Redwood + Google Cloud branded A2UI v0.9 & v0.8 receipt card for a DML update or delete."""
    sid = surface_id or f"nfl-dml-receipt-{uuid.uuid4().hex[:8]}"
    op_type = mutation_result.get("operation_type", "DML_MUTATION")
    target_table = mutation_result.get("target_table", "NFL_GAMES")
    target_pk = mutation_result.get("target_pk", "")
    summary = mutation_result.get("summary", "Database record updated.")
    audit_id = mutation_result.get("audit_id", "N/A")
    rows_affected = mutation_result.get("rows_affected", 1)

    diff_rows: List[Dict[str, Any]] = []
    before_obj = mutation_result.get("before") or {}
    after_obj = mutation_result.get("after") or {}

    if isinstance(before_obj, dict) and isinstance(after_obj, dict):
        all_keys = sorted(set(before_obj.keys()) | set(after_obj.keys()))
        for k in all_keys:
            b_val = before_obj.get(k)
            a_val = after_obj.get(k)
            if isinstance(b_val, (dict, list)) or isinstance(a_val, (dict, list)):
                b_str = json.dumps(b_val, default=str)[:120]
                a_str = json.dumps(a_val, default=str)[:120]
            else:
                b_str = str(b_val)
                a_str = str(a_val)
            if b_str != a_str:
                diff_rows.append(
                    {
                        "FIELD": k,
                        "BEFORE_VALUE": b_str,
                        "AFTER_VALUE": a_str,
                    }
                )

    upper_tbl = str(target_table).upper()
    if "HEALTHCARE" in upper_tbl:
        dml_engine_label = "Oracle on GCE"
        audit_table_label = "INDUSTRY_HEALTHCARE.HEALTHCARE_AUDIT_LOG"
    elif "RETAIL" in upper_tbl:
        dml_engine_label = "Oracle BaseDB 26ai"
        audit_table_label = "INDUSTRY_RETAIL.RETAIL_AUDIT_LOG"
    elif "BANKING" in upper_tbl:
        dml_engine_label = "Oracle Autonomous DB"
        audit_table_label = "INDUSTRY_BANKING.BANKING_AUDIT_LOG"
    else:
        dml_engine_label = "Oracle Autonomous DB"
        audit_table_label = "SPORTS_NFL.NFL_AUDIT_LOG"

    dml_title = f"{op_type}: {target_table} ({target_pk})"
    dml_subtitle = f"Governed {dml_engine_label} DML Transaction • Audit ID #{audit_id} • Rows Affected: {rows_affected}"
    dml_narrative = f"{summary} Rollback snapshot persisted in {audit_table_label} (audit_id={audit_id})."
    dml_badge = f"GOVERNED DML TRANSACTION • AUDIT #{audit_id}"

    hdr_comps, hdr_card_id = _build_cobranded_header_components(
        prefix="dml_hdr",
        title=dml_title,
        subtitle=dml_subtitle,
        narrative_summary=dml_narrative,
        source_badge=dml_badge,
    )

    components: List[Dict[str, Any]] = list(hdr_comps)
    child_ids: List[str] = [hdr_card_id]
    data_model_root: Dict[str, Any] = {}

    if diff_rows:
        data_model_root["diffTableData"] = build_rich_table_data(diff_rows)
        components.append(
            build_material_text(
                "dml_diff_heading",
                "**Before vs. After Field Audit Trail**",
                "h5",
                style={"color": BRAND_PALETTE["oracle_red"], "fontWeight": "700"},
            )
        )
        components.append(build_rich_table_component("dml_diff_table", "/diffTableData"))
        components.append(
            {
                "id": "dml_diff_col",
                "component": "MaterialColumn",
                "children": ["dml_diff_heading", "dml_diff_table"],
                "justify": "start",
                "style": {"gap": "6px", "width": "100%"},
            }
        )
        components.append(
            {
                "id": "dml_diff_card",
                "component": "MaterialCard",
                "children": ["dml_diff_col"],
                "appearance": "outlined",
                "style": {
                    "backgroundColor": "#FFFFFF",
                    "borderTop": f"4px solid {BRAND_PALETTE['google_green']}",
                    "borderRadius": "14px",
                    "padding": "16px",
                },
            }
        )
        child_ids.append("dml_diff_card")

    components.append(
        {
            "id": "root",
            "component": "MaterialColumn",
            "children": child_ids,
            "justify": "start",
            "style": {"gap": "14px", "width": "100%"},
        }
    )

    messages: List[Dict[str, Any]] = [
        {
            "version": "v0.9",
            "createSurface": {
                "surfaceId": sid,
                "catalogId": GEMINI_ENTERPRISE_A2UI_CATALOG_URI,
                "theme": {
                    "primaryColor": BRAND_PALETTE["oracle_red"],
                    "iconUrl": ORACLE_BADGE_ICON_URL,
                    "agentDisplayName": "Oracle AI Database 26ai × Google Cloud Gemini Enterprise",
                },
            },
        },
    ]
    if data_model_root:
        messages.append(
            {
                "version": "v0.9",
                "updateDataModel": {
                    "surfaceId": sid,
                    "path": "/",
                    "value": data_model_root,
                },
            }
        )
    messages.append(
        {
            "version": "v0.9",
            "updateComponents": {
                "surfaceId": sid,
                "components": components,
            },
        }
    )

    v08_messages = build_v08_dml_mutation_messages(
        sid=sid,
        title=dml_title,
        subtitle=dml_subtitle,
        narrative_summary=dml_narrative,
        source_badge=dml_badge,
        diff_rows=diff_rows,
        audit_table_label=audit_table_label,
    )

    return {
        "surface_id": sid,
        "catalog_id": GEMINI_ENTERPRISE_A2UI_CATALOG_URI,
        "messages": messages,
        "v08_messages": v08_messages,
        "data_model": data_model_root,
        "jsonl": "\n".join(json.dumps(m) for m in messages),
        "datapart_wrapped": "".join(wrap_a2ui_message_envelope(m) for m in messages),
        "v08_datapart_wrapped": "".join(
            wrap_a2ui_message_envelope(m) for m in v08_messages
        ),
    }


# ============================================================================
# Section 10: ADK `google.genai.types.Part` Envelope Adapters
# ============================================================================
def make_adk_a2ui_parts(messages: List[Dict[str, Any]]) -> List[Any]:
    """Wrap each A2UI message into a `google.genai.types.Part` for Gemini Enterprise UI rendering.

    Each message is serialized into a `text/plain` inline Blob wrapped in
    `<a2a_datapart_json>{"data": msg, "metadata": {"mimeType": "application/json+a2ui"}}</a2a_datapart_json>`.
    """
    from google.genai import types  # type: ignore

    parts = []
    for msg in messages:
        envelope_str = wrap_a2ui_message_envelope(msg)
        parts.append(
            types.Part(
                inline_data=types.Blob(
                    mime_type="text/plain",
                    data=envelope_str.encode("utf-8"),
                )
            )
        )
    return parts


def make_adk_a2ui_part(messages: List[Dict[str, Any]]):
    """Backward-compatible helper returning the first wrapped Part (prefer `make_adk_a2ui_parts`)."""
    parts = make_adk_a2ui_parts(messages)
    return parts[0] if parts else None
