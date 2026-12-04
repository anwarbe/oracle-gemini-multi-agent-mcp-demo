"""Universal Multi-Industry Oracle Database MCP Server (`oracle-enterprise-analytics-mcp`).

Provides both:
  1. A standard Model Context Protocol (MCP) server via `FastMCP`
     (`python3 -m mcp_server.oracle_mcp_server`), and
  2. Direct ADK 2.0 `FunctionTool`-compatible callables for in-process Vertex AI
     Agent Engine execution.

Capabilities:
  - Multi-topology Oracle Database connectivity (Autonomous AI Database 26ai/19c,
    Base Database Service 26ai CDB/PDB, Exadata@GCP, and Oracle on GCE) via
    `config/database_config.yaml`.
  - Multi-MCP execution across 5 live mechanisms (`gcp_managed_oracle_mcp`,
    `oracle_ords_mcp`, `custom_fastmcp`, `mcp_toolbox_cloud_run`,
    `oracle_db_mcp_java_toolkit`, plus optional `oracle_sqlcl_mcp`).
  - Four built-in enterprise industry domains (plus universal cross-schema tools
    for onboarding any additional Oracle dataset):
      * `INDUSTRY_RETAIL`     (Top 20 US Retail Leaders)
      * `INDUSTRY_BANKING`    (Top 50 US Banks)
      * `INDUSTRY_HEALTHCARE` (Top 25 US Healthcare Systems)
      * `SPORTS_NFL`          (20-Year NFL Relational Analytics, 2006–2025)
  - Defense-in-depth read-only SQL validation (blocks DDL/DML/PLSQL/exfiltration
    packages and stacked statements) + governed transactional DML mutations with
    automatic JSON before/after audit snapshots (`*_AUDIT_LOG`).
"""

from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional, Tuple

from mcp_server.db_connector import get_db_engine
from mcp_server.gcp_executesql_client import GcpOracleExecuteSqlMcpClient
from mcp_server.mcp_backends import (
    MCP_BACKEND_LABELS,
    MCP_BACKEND_SHORT_BADGES,
    set_runtime_schema_mcp_backend,
    validate_oracle_identifier,
)

# ============================================================================
# Section 1: Domain Table Allowlists & Hardened Read-Only SQL Validator
# ============================================================================
NFL_CORE_TABLES = [
    "NFL_TEAMS",
    "NFL_TEAM_PERFORMANCE",
    "NFL_GAMES",
    "NFL_PLAYERS",
    "NFL_PLAYER_STATS",
    "NFL_COACHES",
    "NFL_DRAFT_PICKS",
    "NFL_STADIUMS",
    "NFL_AUDIT_LOG",
]

RETAIL_CORE_TABLES = [
    "RETAIL_COMPANIES",
    "RETAIL_FINANCIALS",
    "RETAIL_STORES_LOCATIONS",
    "RETAIL_EMPLOYEES_DEMOGRAPHICS",
    "RETAIL_PRODUCTS",
    "RETAIL_REGIONAL_DEMAND",
    "RETAIL_BUYER_SEGMENTS",
    "RETAIL_CAMPAIGNS_MARKETING",
    "RETAIL_AUDIT_LOG",
]

BANKING_CORE_TABLES = [
    "BANKING_INSTITUTIONS",
    "BANKING_HISTORY_MILESTONES",
    "BANKING_FINANCIALS",
    "BANKING_LOCATIONS_CITIES",
    "BANKING_EMPLOYEES_SALARIES",
    "BANKING_PRODUCTS_SERVICES",
    "BANKING_CLIENT_SEGMENTS",
    "BANKING_AUDIT_LOG",
]

HEALTHCARE_CORE_TABLES = [
    "HEALTHCARE_ORGANIZATIONS",
    "HEALTHCARE_FINANCIALS",
    "HEALTHCARE_FACILITIES_LOCATIONS",
    "HEALTHCARE_EMPLOYEES_DEMOGRAPHICS",
    "HEALTHCARE_SERVICES_OPERATIONS",
    "HEALTHCARE_REGIONAL_DEMAND",
    "HEALTHCARE_BUYERS_PATIENTS_COMMERCIAL",
    "HEALTHCARE_CAMPAIGNS_CONFERENCES",
    "HEALTHCARE_AUDIT_LOG",
]

MAX_READONLY_SQL_LENGTH = 16_384

_FORBIDDEN_READONLY_PATTERNS = re.compile(
    r"\b("
    r"INSERT|UPDATE|DELETE|DROP|ALTER|TRUNCATE|MERGE|GRANT|REVOKE|CREATE|"
    r"EXEC|EXECUTE|CALL|BEGIN|DECLARE|LOCK|PURGE|FLASHBACK|RENAME|COMMENT|"
    r"DBMS_LDAP|DBMS_SCHEDULER|DBMS_JAVA|DBMS_PIPE|DBMS_SQL|DBMS_XMLQUERY|"
    r"UTL_HTTP|UTL_FILE|UTL_TCP|UTL_INADDR|UTL_SMTP|HTTPURITYPE"
    r")\b|SYS\.USER\$",
    flags=re.IGNORECASE,
)


def _strip_single_quoted_literals(sql: str) -> str:
    """Replace `'...'` string literals with empty placeholders before structural SQL inspection."""
    return re.sub(r"'(?:''|[^'])*'", "''", sql)


def _strip_leading_sql_comments(sql: str) -> str:
    """Strip leading `--` line comments and non-hint `/* ... */` block comments."""
    cleaned = sql.strip()
    while True:
        if cleaned.startswith("--"):
            nl = cleaned.find("\n")
            cleaned = "" if nl == -1 else cleaned[nl + 1 :].lstrip()
        elif cleaned.startswith("/*") and not cleaned.startswith("/*+"):
            end = cleaned.find("*/")
            if end == -1:
                break
            cleaned = cleaned[end + 2 :].lstrip()
        else:
            break
    return cleaned


def _validate_read_only_sql(
    sql_query: str,
    tool_name: str,
    dml_hint: str = "Use the dedicated governed DML tools instead.",
) -> Tuple[Optional[str], Optional[Dict[str, Any]]]:
    """Validate that `sql_query` is a single, bounded, strictly read-only SELECT or WITH query."""
    if not sql_query or not sql_query.strip():
        return None, {"status": "error", "message": f"Empty SQL query passed to `{tool_name}`."}
    if len(sql_query) > MAX_READONLY_SQL_LENGTH:
        return None, {
            "status": "error",
            "message": f"SQL query exceeds the {MAX_READONLY_SQL_LENGTH}-character safety limit in `{tool_name}`.",
        }

    cleaned = _strip_leading_sql_comments(sql_query).rstrip(";").strip()
    if not cleaned.upper().startswith(("SELECT", "WITH")):
        return None, {
            "status": "error",
            "message": f"Only SELECT or WITH (CTE) queries are permitted in `{tool_name}`. {dml_hint}",
        }

    unquoted = _strip_single_quoted_literals(cleaned)
    if ";" in unquoted:
        return None, {
            "status": "error",
            "message": f"Multiple semicolon-separated statements are not permitted in `{tool_name}`.",
        }
    if _FORBIDDEN_READONLY_PATTERNS.search(unquoted):
        return None, {
            "status": "error",
            "message": (
                f"DDL, DML, PL/SQL, or restricted system package keywords are not allowed in "
                f"`{tool_name}`. {dml_hint}"
            ),
        }
    return cleaned, None


# ============================================================================
# Section 2: Platform Topology Discovery & Universal Cross-Industry Tools
# ============================================================================
def get_database_topology_and_status() -> Dict[str, Any]:
    """Return active Oracle Database connection topologies, MCP backend options, and runtime status."""
    engine = get_db_engine()
    meta = engine.get_connection_metadata()
    meta["mcp_descriptors"] = GcpOracleExecuteSqlMcpClient.get_adk_and_mcp_descriptor(
        project_id=meta.get("project_id")
    )
    return meta


def list_industry_schema_tables_and_counts(schema: str = "INDUSTRY_RETAIL") -> Dict[str, Any]:
    """Universal cross-industry schema discovery tool supporting any configured Oracle schema."""
    norm_schema = validate_oracle_identifier(schema, "schema")
    if norm_schema == "SPORTS_NFL":
        return list_nfl_schema_tables_and_counts()
    if norm_schema == "INDUSTRY_RETAIL":
        return list_retail_schema_tables_and_counts()
    if norm_schema == "INDUSTRY_BANKING":
        return list_banking_schema_tables_and_counts()
    if norm_schema == "INDUSTRY_HEALTHCARE":
        return list_healthcare_schema_tables_and_counts()

    # Dynamic discovery for any additional custom industry schema onboarded via config
    engine = get_db_engine(schema=norm_schema)
    res = engine.execute_query(
        "SELECT table_name, NVL(num_rows, 0) AS row_count "
        "FROM all_tables WHERE owner = :owner ORDER BY table_name",
        params={"owner": norm_schema},
        max_rows=200,
    )
    counts = {r["TABLE_NAME"]: int(r.get("ROW_COUNT", 0)) for r in res.get("rows", []) if r.get("TABLE_NAME")}
    return {
        "status": res.get("status", "success"),
        "schema": norm_schema,
        "connected_user": engine.profile.username,
        "connection_profile": engine.profile.name,
        "topology": engine.profile.topology,
        "db_version": engine.profile.db_version,
        "table_row_counts": counts,
    }


def execute_read_only_industry_sql(
    schema: str,
    sql_query: str,
    max_rows: int = 200,
    mcp_backend: Optional[str] = None,
) -> Dict[str, Any]:
    """Universal read-only SQL execution tool across any configured Oracle industry schema."""
    norm_schema = validate_oracle_identifier(schema, "schema")
    cleaned, err = _validate_read_only_sql(sql_query, "execute_read_only_industry_sql")
    if err:
        return err
    engine = get_db_engine(schema=norm_schema)
    return engine.execute_query(
        cleaned,
        max_rows=min(max(1, int(max_rows)), 1000),
        query_mode="adhoc_sql",
        mcp_backend_override=mcp_backend,
    )


# ============================================================================
# Section 3: SPORTS_NFL Domain Tools (20-Year NFL Relational Analytics)
# ============================================================================
def list_nfl_schema_tables_and_counts() -> Dict[str, Any]:
    """List all NFL relational tables in the authorized Oracle schema and their exact row counts."""
    engine = get_db_engine()
    counts: Dict[str, int] = {}
    for table in NFL_CORE_TABLES:
        res = engine.execute_query(f"SELECT COUNT(*) AS CNT FROM {table}", max_rows=1)
        rows = res.get("rows", [])
        counts[table] = int(rows[0].get("CNT", 0)) if rows else 0

    return {
        "status": "success",
        "schema": getattr(engine.profile, "schema", None) or engine.config.default_schema,
        "connected_user": engine.profile.username,
        "connection_profile": engine.profile.name,
        "topology": engine.profile.topology,
        "db_version": engine.profile.db_version,
        "runtime_engine": engine._active_engine_type,
        "table_row_counts": counts,
        "views": ["NFL_COACH_CAREER_SUMMARY_V", "NFL_TEAM_SEASON_STANDINGS_V"],
    }


def describe_nfl_table_schema(table_name: str) -> Dict[str, Any]:
    """Return column names and sample rows for a specified NFL table or view."""
    clean_table = table_name.strip().upper()
    allowed = set(NFL_CORE_TABLES + ["NFL_COACH_CAREER_SUMMARY_V", "NFL_TEAM_SEASON_STANDINGS_V"])
    if clean_table not in allowed:
        return {
            "status": "error",
            "message": f"Unknown table '{table_name}'. Allowed tables/views: {sorted(allowed)}",
        }
    engine = get_db_engine()
    sample = engine.execute_query(f"SELECT * FROM {clean_table} FETCH FIRST 5 ROWS ONLY", max_rows=5)
    return {
        "status": "success",
        "table_name": clean_table,
        "columns": sample.get("columns", []),
        "sample_rows": sample.get("rows", []),
    }


def execute_read_only_nfl_sql(sql_query: str, max_rows: int = 200) -> Dict[str, Any]:
    """Execute a validated read-only SELECT query against the `SPORTS_NFL` relational schema."""
    cleaned, err = _validate_read_only_sql(
        sql_query,
        "execute_read_only_nfl_sql",
        dml_hint="Use the dedicated governed DML tools for updates or deletes.",
    )
    if err:
        return err
    engine = get_db_engine()
    return engine.execute_query(cleaned, max_rows=min(max(1, int(max_rows)), 1000))


_TEAM_CITY_ALIAS_MAP: Dict[str, str] = {
    "KANSAS CITY": "KC",
    "KANSAS CITY CHIEFS": "KC",
    "CHIEFS": "KC",
    "PHILADELPHIA": "PHI",
    "PHILADELPHIA EAGLES": "PHI",
    "EAGLES": "PHI",
    "NEW ENGLAND": "NE",
    "NEW ENGLAND PATRIOTS": "NE",
    "PATRIOTS": "NE",
    "BOSTON": "NE",
    "FOXBOROUGH": "NE",
    "TAMPA": "TB",
    "TAMPA BAY": "TB",
    "TAMPA BAY BUCCANEERS": "TB",
    "BUCCANEERS": "TB",
    "SAN FRANCISCO": "SF",
    "SAN FRANCISCO 49ERS": "SF",
    "49ERS": "SF",
    "LOS ANGELES RAMS": "LA",
    "RAMS": "LA",
    "LOS ANGELES": "LA",
    "DENVER": "DEN",
    "DENVER BRONCOS": "DEN",
    "BRONCOS": "DEN",
    "SEATTLE": "SEA",
    "SEATTLE SEAHAWKS": "SEA",
    "SEAHAWKS": "SEA",
    "BALTIMORE": "BAL",
    "BALTIMORE RAVENS": "BAL",
    "RAVENS": "BAL",
    "GREEN BAY": "GB",
    "GREEN BAY PACKERS": "GB",
    "PACKERS": "GB",
    "NEW YORK GIANTS": "NYG",
    "GIANTS": "NYG",
    "NEW ORLEANS": "NO",
    "NEW ORLEANS SAINTS": "NO",
    "SAINTS": "NO",
    "PITTSBURGH": "PIT",
    "PITTSBURGH STEELERS": "PIT",
    "STEELERS": "PIT",
    "INDIANAPOLIS": "IND",
    "INDIANAPOLIS COLTS": "IND",
    "COLTS": "IND",
    "DALLAS": "DAL",
    "DALLAS COWBOYS": "DAL",
    "COWBOYS": "DAL",
    "BUFFALO": "BUF",
    "BUFFALO BILLS": "BUF",
    "BILLS": "BUF",
    "DETROIT": "DET",
    "DETROIT LIONS": "DET",
    "LIONS": "DET",
}


def _resolve_team_abbr(team_or_city: Optional[str]) -> Optional[str]:
    """Normalize a 2/3-letter team code, city name, or franchise name to `TEAM_ABBR`."""
    if not team_or_city or not team_or_city.strip():
        return None
    cleaned = team_or_city.strip().upper()
    if cleaned in _TEAM_CITY_ALIAS_MAP:
        return _TEAM_CITY_ALIAS_MAP[cleaned]
    if len(cleaned) <= 3:
        return cleaned
    for alias, code in _TEAM_CITY_ALIAS_MAP.items():
        if alias in cleaned or cleaned in alias:
            return code
    return cleaned


def query_nfl_analytics_summary(
    category: str,
    season_start: int = 2006,
    season_end: int = 2025,
    team_abbr: Optional[str] = None,
    top_n: int = 15,
) -> Dict[str, Any]:
    """Run curated high-speed analytical queries across the 20-year NFL dataset.

    Supported `category` values:
      - `championship_cities`     : Cities and franchises with the most Super Bowl championships (`GAME_TYPE = 'SB'`)
      - `super_bowl_winners`      : Super Bowl winning teams and scores by season (`GAME_TYPE = 'SB'`)
      - `championship_td_leaders` : Top touchdown scorers (rushing + receiving TDs) in a team's Super Bowl championship seasons
      - `passing_leaders`         : Top quarterbacks by passing yards and touchdowns
      - `rushing_leaders`         : Top rushers by rushing yards and touchdowns
      - `receiving_leaders`       : Top receivers by receiving yards and receptions
      - `coaching_leaders`        : Top head coaches by career wins and win percentage
      - `team_win_totals`         : Franchise win/loss records and scoring margins
      - `attendance_trends`       : Season-by-season average and total game attendance
      - `roof_scoring_split`      : Average points scored by stadium roof type (dome vs outdoors)
      - `draft_value_leaders`     : Colleges and franchises producing the highest Career AV / Pro Bowls
    """
    engine = get_db_engine()
    cat = category.strip().lower()
    params: Dict[str, Any] = {
        "s_start": int(season_start),
        "s_end": int(season_end),
    }
    team_filter_pstats = ""
    team_filter_perf = ""
    sb_winner_filter = ""
    resolved_team = _resolve_team_abbr(team_abbr)
    if resolved_team:
        params["team"] = resolved_team
        team_filter_pstats = " AND ps.team_abbr = :team " if cat == "championship_td_leaders" else " AND team_abbr = :team "
        team_filter_perf = " AND team_abbr = :team "
        sb_winner_filter = " AND g.winner_team = :team "

    limit = min(max(1, int(top_n)), 50)

    if cat in ("championship_cities", "super_bowl_winners"):
        sql = f"""
        SELECT
            t.city AS city,
            t.team_name AS team_name,
            t.team_abbr AS team_abbr,
            t.conference AS conference,
            COUNT(*) AS championships
        FROM NFL_GAMES g
        JOIN NFL_TEAMS t ON g.winner_team = t.team_abbr
        WHERE g.game_type = 'SB'
          AND g.season BETWEEN :s_start AND :s_end
        GROUP BY t.city, t.team_name, t.team_abbr, t.conference
        ORDER BY championships DESC, t.city ASC
        FETCH FIRST {limit} ROWS ONLY
        """
    elif cat == "championship_td_leaders":
        sql = f"""
        SELECT
            ps.player_name AS player_name,
            MAX(ps.position) AS position,
            MAX(ps.team_abbr) AS team_abbr,
            SUM(COALESCE(ps.rushing_tds, 0) + COALESCE(ps.receiving_tds, 0)) AS total_tds,
            SUM(COALESCE(ps.rushing_tds, 0)) AS rushing_tds,
            SUM(COALESCE(ps.receiving_tds, 0)) AS receiving_tds,
            SUM(COALESCE(ps.passing_tds, 0)) AS passing_tds,
            COUNT(DISTINCT ps.season) AS championship_seasons
        FROM NFL_PLAYER_STATS ps
        WHERE ps.week = 0
          AND ps.season BETWEEN :s_start AND :s_end
          {team_filter_pstats}
          AND ps.season IN (
              SELECT DISTINCT g.season
                FROM NFL_GAMES g
               WHERE g.game_type = 'SB'
                 AND g.season BETWEEN :s_start AND :s_end
                 {sb_winner_filter}
          )
        GROUP BY ps.player_id, ps.player_name
        HAVING SUM(COALESCE(ps.rushing_tds, 0) + COALESCE(ps.receiving_tds, 0)) > 0
        ORDER BY total_tds DESC, receiving_tds DESC
        FETCH FIRST {limit} ROWS ONLY
        """
    elif cat == "passing_leaders":
        sql = f"""
        SELECT
            player_name,
            MAX(team_abbr) AS team_abbr,
            SUM(completions) AS completions,
            SUM(attempts) AS attempts,
            ROUND(SUM(passing_yards), 0) AS passing_yards,
            SUM(passing_tds) AS passing_tds,
            SUM(interceptions) AS interceptions,
            ROUND(SUM(fantasy_points_ppr), 1) AS total_ppr_points
        FROM NFL_PLAYER_STATS
        WHERE week = 0 AND season_type = 'REG'
          AND season BETWEEN :s_start AND :s_end
          {team_filter_pstats}
        GROUP BY player_id, player_name
        ORDER BY passing_yards DESC
        FETCH FIRST {limit} ROWS ONLY
        """
    elif cat == "rushing_leaders":
        sql = f"""
        SELECT
            player_name,
            MAX(position) AS position,
            MAX(team_abbr) AS team_abbr,
            SUM(carries) AS carries,
            ROUND(SUM(rushing_yards), 0) AS rushing_yards,
            SUM(rushing_tds) AS rushing_tds,
            ROUND(SUM(rushing_yards) * 1.0 / NULLIF(SUM(carries), 0), 2) AS yards_per_carry
        FROM NFL_PLAYER_STATS
        WHERE week = 0 AND season_type = 'REG'
          AND season BETWEEN :s_start AND :s_end
          {team_filter_pstats}
        GROUP BY player_id, player_name
        HAVING SUM(carries) >= 50
        ORDER BY rushing_yards DESC
        FETCH FIRST {limit} ROWS ONLY
        """
    elif cat == "receiving_leaders":
        sql = f"""
        SELECT
            player_name,
            MAX(position) AS position,
            MAX(team_abbr) AS team_abbr,
            SUM(receptions) AS receptions,
            SUM(targets) AS targets,
            ROUND(SUM(receiving_yards), 0) AS receiving_yards,
            SUM(receiving_tds) AS receiving_tds
        FROM NFL_PLAYER_STATS
        WHERE week = 0 AND season_type = 'REG'
          AND season BETWEEN :s_start AND :s_end
          {team_filter_pstats}
        GROUP BY player_id, player_name
        ORDER BY receiving_yards DESC
        FETCH FIRST {limit} ROWS ONLY
        """
    elif cat == "coaching_leaders":
        sql = f"""
        SELECT
            coach_name,
            COUNT(*) AS games_coached,
            SUM(CASE WHEN game_outcome = 'W' THEN 1 ELSE 0 END) AS wins,
            SUM(CASE WHEN game_outcome = 'L' THEN 1 ELSE 0 END) AS losses,
            ROUND(
                SUM(CASE WHEN game_outcome = 'W' THEN 1.0 ELSE 0.0 END) * 100.0 / NULLIF(COUNT(*), 0),
                1
            ) AS win_pct,
            SUM(CASE WHEN game_type = 'SB' AND game_outcome = 'W' THEN 1 ELSE 0 END) AS super_bowl_wins
        FROM NFL_COACHES
        WHERE season BETWEEN :s_start AND :s_end
          {team_filter_perf}
        GROUP BY coach_name
        HAVING COUNT(*) >= 16
        ORDER BY wins DESC
        FETCH FIRST {limit} ROWS ONLY
        """
    elif cat == "team_win_totals":
        sql = f"""
        SELECT
            team_abbr,
            MAX(team_name) AS team_name,
            MAX(conference) AS conference,
            MAX(division) AS division,
            COUNT(*) AS games_played,
            SUM(CASE WHEN result = 'W' THEN 1 ELSE 0 END) AS wins,
            SUM(CASE WHEN result = 'L' THEN 1 ELSE 0 END) AS losses,
            SUM(points_scored) AS points_for,
            SUM(points_allowed) AS points_against,
            SUM(point_margin) AS net_point_margin
        FROM NFL_TEAM_PERFORMANCE
        WHERE game_type = 'REG'
          AND season BETWEEN :s_start AND :s_end
          {team_filter_perf}
        GROUP BY team_abbr
        ORDER BY wins DESC
        FETCH FIRST {limit} ROWS ONLY
        """
    elif cat == "attendance_trends":
        sql = """
        SELECT
            season,
            COUNT(*) AS total_games,
            ROUND(AVG(attendance), 0) AS avg_attendance,
            SUM(attendance) AS total_season_attendance,
            ROUND(AVG(total_points), 1) AS avg_total_points
        FROM NFL_GAMES
        WHERE game_type = 'REG'
          AND season BETWEEN :s_start AND :s_end
        GROUP BY season
        ORDER BY season ASC
        """
    elif cat == "roof_scoring_split":
        sql = """
        SELECT
            roof_type,
            COUNT(*) AS games_played,
            ROUND(AVG(total_points), 2) AS avg_total_points,
            ROUND(AVG(home_score), 2) AS avg_home_score,
            ROUND(AVG(away_score), 2) AS avg_away_score,
            ROUND(AVG(attendance), 0) AS avg_attendance
        FROM NFL_GAMES
        WHERE season BETWEEN :s_start AND :s_end
          AND total_points IS NOT NULL
        GROUP BY roof_type
        ORDER BY games_played DESC
        """
    elif cat == "draft_value_leaders":
        sql = f"""
        SELECT
            college,
            COUNT(*) AS players_drafted,
            SUM(CASE WHEN round = 1 THEN 1 ELSE 0 END) AS first_round_picks,
            SUM(pro_bowls) AS total_pro_bowls,
            SUM(all_pro_first_team) AS total_first_team_all_pro,
            SUM(weighted_career_av) AS total_career_av
        FROM NFL_DRAFT_PICKS
        WHERE season BETWEEN :s_start AND :s_end
          AND college IS NOT NULL AND college != ''
        GROUP BY college
        ORDER BY total_career_av DESC
        FETCH FIRST {limit} ROWS ONLY
        """
    else:
        return {
            "status": "error",
            "message": (
                f"Unsupported category '{category}'. Choose from: championship_cities, "
                "super_bowl_winners, championship_td_leaders, passing_leaders, rushing_leaders, "
                "receiving_leaders, coaching_leaders, team_win_totals, attendance_trends, "
                "roof_scoring_split, draft_value_leaders."
            ),
        }

    res = engine.execute_query(sql, params=params, max_rows=limit)
    res["category"] = cat
    res["season_window"] = f"{season_start}-{season_end}"
    res["resolved_team_abbr"] = resolved_team
    return res


# ============================================================================
# Governed DML / CRUD Tools (Satisfying All Definition of Done Requirements)
# ============================================================================

def update_team_name(
    team_abbr: str,
    new_team_name: str,
    new_city: Optional[str] = None,
    new_nickname: Optional[str] = None,
    new_head_coach: Optional[str] = None,
) -> Dict[str, Any]:
    """Update an NFL franchise's name (and optional city/nickname/coach) across `NFL_TEAMS`, `NFL_GAMES`, and `NFL_TEAM_PERFORMANCE`."""
    abbr = team_abbr.strip().upper()
    clean_name = new_team_name.strip()
    if not abbr or not clean_name:
        return {"status": "error", "message": "Both `team_abbr` and `new_team_name` are required."}

    engine = get_db_engine()
    existing = engine.execute_query(
        "SELECT * FROM NFL_TEAMS WHERE team_abbr = :abbr",
        params={"abbr": abbr},
        max_rows=1,
    )
    if not existing.get("rows"):
        return {"status": "error", "message": f"Team '{abbr}' not found in NFL_TEAMS."}

    before_row = existing["rows"][0]
    city_val = new_city.strip() if new_city else before_row.get("CITY")
    nick_val = (
        new_nickname.strip()
        if new_nickname
        else (clean_name.split()[-1] if " " in clean_name else clean_name)
    )
    coach_val = new_head_coach.strip() if new_head_coach else before_row.get("HEAD_COACH")

    dml_list: List[Tuple[str, Dict[str, Any]]] = [
        (
            """
            UPDATE NFL_TEAMS
               SET team_name = :team_name,
                   city = :city,
                   nickname = :nickname,
                   head_coach = :head_coach
             WHERE team_abbr = :abbr
            """,
            {
                "team_name": clean_name,
                "city": city_val,
                "nickname": nick_val,
                "head_coach": coach_val,
                "abbr": abbr,
            },
        ),
        (
            "UPDATE NFL_GAMES SET home_team_name = :team_name WHERE home_team = :abbr",
            {"team_name": clean_name, "abbr": abbr},
        ),
        (
            "UPDATE NFL_GAMES SET away_team_name = :team_name WHERE away_team = :abbr",
            {"team_name": clean_name, "abbr": abbr},
        ),
        (
            "UPDATE NFL_TEAM_PERFORMANCE SET team_name = :team_name WHERE team_abbr = :abbr",
            {"team_name": clean_name, "abbr": abbr},
        ),
        (
            "UPDATE NFL_TEAM_PERFORMANCE SET opponent_name = :team_name WHERE opponent_abbr = :abbr",
            {"team_name": clean_name, "abbr": abbr},
        ),
        (
            "UPDATE NFL_COACHES SET team_name = :team_name WHERE team_abbr = :abbr",
            {"team_name": clean_name, "abbr": abbr},
        ),
    ]

    after_row = dict(before_row)
    after_row.update(
        {
            "TEAM_NAME": clean_name,
            "CITY": city_val,
            "NICKNAME": nick_val,
            "HEAD_COACH": coach_val,
        }
    )

    return engine.execute_dml_with_audit(
        operation_type="UPDATE_TEAM",
        target_table="NFL_TEAMS",
        target_pk=abbr,
        summary_description=f"Updated team {abbr} name from '{before_row.get('TEAM_NAME')}' to '{clean_name}'",
        dml_statements=dml_list,
        before_snapshot=before_row,
        after_snapshot=after_row,
    )


def update_scheduled_game_or_score(
    game_id: str,
    game_date: Optional[str] = None,
    kickoff_time_et: Optional[str] = None,
    home_score: Optional[int] = None,
    away_score: Optional[int] = None,
    attendance: Optional[int] = None,
    stadium_name: Optional[str] = None,
) -> Dict[str, Any]:
    """Update a game's scheduled date, kickoff time, home/away scores, attendance number, or stadium in `NFL_GAMES`."""
    gid = game_id.strip()
    engine = get_db_engine()
    existing = engine.execute_query(
        "SELECT * FROM NFL_GAMES WHERE game_id = :gid",
        params={"gid": gid},
        max_rows=1,
    )
    if not existing.get("rows"):
        return {"status": "error", "message": f"Game '{gid}' not found in NFL_GAMES."}

    before_row = existing["rows"][0]
    new_date = game_date.strip() if game_date is not None else before_row.get("GAME_DATE")
    new_kickoff = (
        kickoff_time_et.strip()
        if kickoff_time_et is not None
        else before_row.get("KICKOFF_TIME_ET")
    )
    new_home_score = int(home_score) if home_score is not None else before_row.get("HOME_SCORE")
    new_away_score = int(away_score) if away_score is not None else before_row.get("AWAY_SCORE")
    new_attendance = int(attendance) if attendance is not None else before_row.get("ATTENDANCE")
    new_stadium = (
        stadium_name.strip() if stadium_name is not None else before_row.get("STADIUM_NAME")
    )

    if new_home_score is not None and new_away_score is not None:
        total_pts = int(new_home_score) + int(new_away_score)
        diff = int(new_home_score) - int(new_away_score)
        if diff > 0:
            winner = before_row.get("HOME_TEAM")
            home_res, away_res = "W", "L"
        elif diff < 0:
            winner = before_row.get("AWAY_TEAM")
            home_res, away_res = "L", "W"
        else:
            winner = "TIE"
            home_res, away_res = "T", "T"
    else:
        total_pts = before_row.get("TOTAL_POINTS")
        diff = before_row.get("POINT_DIFFERENTIAL")
        winner = before_row.get("WINNER_TEAM")
        home_res, away_res = None, None

    dml_list: List[Tuple[str, Dict[str, Any]]] = [
        (
            """
            UPDATE NFL_GAMES
               SET game_date = :game_date,
                   kickoff_time_et = :kickoff_time_et,
                   home_score = :home_score,
                   away_score = :away_score,
                   total_points = :total_points,
                   point_differential = :point_differential,
                   winner_team = :winner_team,
                   attendance = :attendance,
                   stadium_name = :stadium_name
             WHERE game_id = :gid
            """,
            {
                "game_date": new_date,
                "kickoff_time_et": new_kickoff,
                "home_score": new_home_score,
                "away_score": new_away_score,
                "total_points": total_pts,
                "point_differential": diff,
                "winner_team": winner,
                "attendance": new_attendance,
                "stadium_name": new_stadium,
                "gid": gid,
            },
        ),
        (
            """
            UPDATE NFL_TEAM_PERFORMANCE
               SET game_date = :game_date,
                   points_scored = :home_score,
                   points_allowed = :away_score,
                   point_margin = :home_margin,
                   result = :home_res,
                   attendance = :attendance
             WHERE game_id = :gid AND home_away = 'HOME'
            """,
            {
                "game_date": new_date,
                "home_score": new_home_score,
                "away_score": new_away_score,
                "home_margin": diff,
                "home_res": home_res,
                "attendance": new_attendance,
                "gid": gid,
            },
        ),
        (
            """
            UPDATE NFL_TEAM_PERFORMANCE
               SET game_date = :game_date,
                   points_scored = :away_score,
                   points_allowed = :home_score,
                   point_margin = :away_margin,
                   result = :away_res,
                   attendance = :attendance
             WHERE game_id = :gid AND home_away = 'AWAY'
            """,
            {
                "game_date": new_date,
                "away_score": new_away_score,
                "home_score": new_home_score,
                "away_margin": (-diff) if diff is not None else None,
                "away_res": away_res,
                "attendance": new_attendance,
                "gid": gid,
            },
        ),
    ]

    after_row = dict(before_row)
    after_row.update(
        {
            "GAME_DATE": new_date,
            "KICKOFF_TIME_ET": new_kickoff,
            "HOME_SCORE": new_home_score,
            "AWAY_SCORE": new_away_score,
            "TOTAL_POINTS": total_pts,
            "POINT_DIFFERENTIAL": diff,
            "WINNER_TEAM": winner,
            "ATTENDANCE": new_attendance,
            "STADIUM_NAME": new_stadium,
        }
    )

    return engine.execute_dml_with_audit(
        operation_type="UPDATE_GAME",
        target_table="NFL_GAMES",
        target_pk=gid,
        summary_description=(
            f"Updated game {gid}: date={new_date}, score={before_row.get('AWAY_TEAM')} {new_away_score} @ "
            f"{before_row.get('HOME_TEAM')} {new_home_score}, attendance={new_attendance}"
        ),
        dml_statements=dml_list,
        before_snapshot=before_row,
        after_snapshot=after_row,
    )


def update_player_profile_or_stats(
    player_id_or_name: str,
    new_player_name: Optional[str] = None,
    season: Optional[int] = None,
    week: int = 0,
    passing_yards: Optional[float] = None,
    passing_tds: Optional[int] = None,
    interceptions: Optional[int] = None,
    rushing_yards: Optional[float] = None,
    rushing_tds: Optional[int] = None,
    receptions: Optional[int] = None,
    receiving_yards: Optional[float] = None,
    receiving_tds: Optional[int] = None,
    fantasy_points_ppr: Optional[float] = None,
) -> Dict[str, Any]:
    """Update a player's name in `NFL_PLAYERS` / `NFL_PLAYER_STATS` and/or modify their season or weekly statistics."""
    lookup = player_id_or_name.strip()
    engine = get_db_engine()

    # Resolve player by exact player_id or case-insensitive player_name
    player_res = engine.execute_query(
        """
        SELECT * FROM NFL_PLAYERS
         WHERE player_id = :lookup
            OR UPPER(player_name) = UPPER(:lookup)
         ORDER BY rookie_year DESC
         FETCH FIRST 1 ROWS ONLY
        """,
        params={"lookup": lookup},
        max_rows=1,
    )
    if not player_res.get("rows"):
        return {
            "status": "error",
            "message": f"Player '{lookup}' not found in NFL_PLAYERS.",
        }

    player_row = player_res["rows"][0]
    pid = player_row["PLAYER_ID"]
    current_name = player_row["PLAYER_NAME"]

    dml_list: List[Tuple[str, Dict[str, Any]]] = []
    before_snap: Dict[str, Any] = {"player": player_row}
    after_snap: Dict[str, Any] = {"player": dict(player_row)}

    if new_player_name and new_player_name.strip():
        clean_new_name = new_player_name.strip()
        parts = clean_new_name.split(" ", 1)
        first_n = parts[0]
        last_n = parts[1] if len(parts) > 1 else ""
        dml_list.append(
            (
                """
                UPDATE NFL_PLAYERS
                   SET player_name = :new_name,
                       first_name = :first_n,
                       last_name = :last_n
                 WHERE player_id = :pid
                """,
                {
                    "new_name": clean_new_name,
                    "first_n": first_n,
                    "last_n": last_n,
                    "pid": pid,
                },
            )
        )
        dml_list.append(
            (
                "UPDATE NFL_PLAYER_STATS SET player_name = :new_name WHERE player_id = :pid",
                {"new_name": clean_new_name, "pid": pid},
            )
        )
        dml_list.append(
            (
                "UPDATE NFL_DRAFT_PICKS SET player_name = :new_name WHERE gsis_id = :pid",
                {"new_name": clean_new_name, "pid": pid},
            )
        )
        after_snap["player"]["PLAYER_NAME"] = clean_new_name

    stat_fields_provided = any(
        val is not None
        for val in (
            passing_yards,
            passing_tds,
            interceptions,
            rushing_yards,
            rushing_tds,
            receptions,
            receiving_yards,
            receiving_tds,
            fantasy_points_ppr,
        )
    )

    if stat_fields_provided:
        # Locate target stat row (defaulting to latest season summary week=0 if season omitted)
        if season is not None:
            stat_res = engine.execute_query(
                """
                SELECT * FROM NFL_PLAYER_STATS
                 WHERE player_id = :pid AND season = :season AND week = :week
                 FETCH FIRST 1 ROWS ONLY
                """,
                params={"pid": pid, "season": int(season), "week": int(week)},
                max_rows=1,
            )
        else:
            stat_res = engine.execute_query(
                """
                SELECT * FROM NFL_PLAYER_STATS
                 WHERE player_id = :pid AND week = :week
                 ORDER BY season DESC
                 FETCH FIRST 1 ROWS ONLY
                """,
                params={"pid": pid, "week": int(week)},
                max_rows=1,
            )

        if not stat_res.get("rows"):
            return {
                "status": "error",
                "message": f"No statistics row found for player '{current_name}' ({pid}) in season={season}, week={week}.",
            }

        stat_row = stat_res["rows"][0]
        stat_id = stat_row["STAT_ID"]
        before_snap["stats"] = stat_row

        updated_stats = {
            "passing_yards": float(passing_yards) if passing_yards is not None else stat_row.get("PASSING_YARDS"),
            "passing_tds": int(passing_tds) if passing_tds is not None else stat_row.get("PASSING_TDS"),
            "interceptions": int(interceptions) if interceptions is not None else stat_row.get("INTERCEPTIONS"),
            "rushing_yards": float(rushing_yards) if rushing_yards is not None else stat_row.get("RUSHING_YARDS"),
            "rushing_tds": int(rushing_tds) if rushing_tds is not None else stat_row.get("RUSHING_TDS"),
            "receptions": int(receptions) if receptions is not None else stat_row.get("RECEPTIONS"),
            "receiving_yards": float(receiving_yards) if receiving_yards is not None else stat_row.get("RECEIVING_YARDS"),
            "receiving_tds": int(receiving_tds) if receiving_tds is not None else stat_row.get("RECEIVING_TDS"),
            "fantasy_points_ppr": float(fantasy_points_ppr) if fantasy_points_ppr is not None else stat_row.get("FANTASY_POINTS_PPR"),
            "stat_id": stat_id,
        }

        dml_list.append(
            (
                """
                UPDATE NFL_PLAYER_STATS
                   SET passing_yards = :passing_yards,
                       passing_tds = :passing_tds,
                       interceptions = :interceptions,
                       rushing_yards = :rushing_yards,
                       rushing_tds = :rushing_tds,
                       receptions = :receptions,
                       receiving_yards = :receiving_yards,
                       receiving_tds = :receiving_tds,
                       fantasy_points_ppr = :fantasy_points_ppr
                 WHERE stat_id = :stat_id
                """,
                updated_stats,
            )
        )
        after_stat_copy = dict(stat_row)
        for k, v in updated_stats.items():
            after_stat_copy[k.upper()] = v
        after_snap["stats"] = after_stat_copy

    if not dml_list:
        return {
            "status": "error",
            "message": "Provide `new_player_name` and/or at least one statistic field to update.",
        }

    return engine.execute_dml_with_audit(
        operation_type="UPDATE_PLAYER",
        target_table="NFL_PLAYERS / NFL_PLAYER_STATS",
        target_pk=pid,
        summary_description=f"Updated player profile/statistics for {current_name} ({pid})",
        dml_statements=dml_list,
        before_snapshot=before_snap,
        after_snapshot=after_snap,
    )


def delete_nfl_game(
    game_id: str,
    reason: str = "User requested game deletion via Gemini Enterprise",
) -> Dict[str, Any]:
    """Delete a game from `NFL_GAMES` (and dependent rows in `NFL_TEAM_PERFORMANCE` / `NFL_COACHES`) with full audit backup for instant restore."""
    gid = game_id.strip()
    engine = get_db_engine()
    game_res = engine.execute_query(
        "SELECT * FROM NFL_GAMES WHERE game_id = :gid",
        params={"gid": gid},
        max_rows=1,
    )
    if not game_res.get("rows"):
        return {"status": "error", "message": f"Game '{gid}' not found in NFL_GAMES."}

    perf_res = engine.execute_query(
        "SELECT * FROM NFL_TEAM_PERFORMANCE WHERE game_id = :gid",
        params={"gid": gid},
        max_rows=10,
    )
    coach_res = engine.execute_query(
        "SELECT * FROM NFL_COACHES WHERE game_id = :gid",
        params={"gid": gid},
        max_rows=10,
    )

    before_snapshot = {
        "game": game_res["rows"][0],
        "team_performance": perf_res.get("rows", []),
        "coaches": coach_res.get("rows", []),
        "deletion_reason": reason,
    }

    dml_list: List[Tuple[str, Dict[str, Any]]] = [
        ("DELETE FROM NFL_TEAM_PERFORMANCE WHERE game_id = :gid", {"gid": gid}),
        ("DELETE FROM NFL_COACHES WHERE game_id = :gid", {"gid": gid}),
        ("DELETE FROM NFL_GAMES WHERE game_id = :gid", {"gid": gid}),
    ]

    return engine.execute_dml_with_audit(
        operation_type="DELETE_GAME",
        target_table="NFL_GAMES",
        target_pk=gid,
        summary_description=f"Deleted NFL game {gid} ({reason})",
        dml_statements=dml_list,
        before_snapshot=before_snapshot,
        after_snapshot={"deleted": True, "game_id": gid},
    )


def restore_deleted_game(audit_id: int) -> Dict[str, Any]:
    """Restore a previously deleted NFL game from `NFL_AUDIT_LOG` by `audit_id`."""
    engine = get_db_engine()
    audit_res = engine.execute_query(
        "SELECT * FROM NFL_AUDIT_LOG WHERE audit_id = :aid AND operation_type = 'DELETE_GAME'",
        params={"aid": int(audit_id)},
        max_rows=1,
    )
    if not audit_res.get("rows"):
        return {
            "status": "error",
            "message": f"No DELETE_GAME audit record found with audit_id={audit_id}.",
        }

    audit_row = audit_res["rows"][0]
    snapshot = json.loads(audit_row.get("BEFORE_JSON") or "{}")
    game_row = snapshot.get("game")
    if not game_row:
        return {"status": "error", "message": "Audit snapshot does not contain game data."}

    cols = [c for c in game_row.keys() if c != "UPDATED_AT"]
    placeholders = ", ".join([f":{c}" for c in cols])
    insert_game_sql = f"INSERT INTO NFL_GAMES ({', '.join(cols)}) VALUES ({placeholders})"

    dml_list: List[Tuple[str, Dict[str, Any]]] = [
        (insert_game_sql, {c: game_row[c] for c in cols})
    ]

    for perf in snapshot.get("team_performance", []):
        pcols = list(perf.keys())
        p_place = ", ".join([f":{c}" for c in pcols])
        dml_list.append(
            (
                f"INSERT INTO NFL_TEAM_PERFORMANCE ({', '.join(pcols)}) VALUES ({p_place})",
                {c: perf[c] for c in pcols},
            )
        )

    for c_row in snapshot.get("coaches", []):
        ccols = list(c_row.keys())
        c_place = ", ".join([f":{c}" for c in ccols])
        dml_list.append(
            (
                f"INSERT INTO NFL_COACHES ({', '.join(ccols)}) VALUES ({c_place})",
                {c: c_row[c] for c in ccols},
            )
        )

    return engine.execute_dml_with_audit(
        operation_type="RESTORE_GAME",
        target_table="NFL_GAMES",
        target_pk=str(game_row.get("GAME_ID")),
        summary_description=f"Restored deleted game {game_row.get('GAME_ID')} from audit_id={audit_id}",
        dml_statements=dml_list,
        before_snapshot={"deleted": True},
        after_snapshot=snapshot,
    )


def list_recent_audit_logs(limit: int = 20, schema: str = "SPORTS_NFL") -> Dict[str, Any]:
    """List the most recent DML mutations recorded in the schema's audit log (`NFL_AUDIT_LOG`, `RETAIL_AUDIT_LOG`, `BANKING_AUDIT_LOG`, or `HEALTHCARE_AUDIT_LOG`)."""
    norm_schema = (schema or "SPORTS_NFL").strip().upper()
    engine = get_db_engine(schema=norm_schema)
    audit_tbl = {
        "SPORTS_NFL": "NFL_AUDIT_LOG",
        "INDUSTRY_RETAIL": "RETAIL_AUDIT_LOG",
        "INDUSTRY_BANKING": "BANKING_AUDIT_LOG",
        "INDUSTRY_HEALTHCARE": "HEALTHCARE_AUDIT_LOG",
    }.get(norm_schema, "NFL_AUDIT_LOG")
    safe_limit = min(max(1, int(limit)), 100)
    return engine.execute_query(
        f"""
        SELECT audit_id, operation_type, target_table, target_pk,
               actor_identity, summary_description, created_at
          FROM {audit_tbl}
         ORDER BY audit_id DESC
         FETCH FIRST {safe_limit} ROWS ONLY
        """,
        max_rows=safe_limit,
    )


# ============================================================================
# INDUSTRY_RETAIL Tools (Admin: INDUSTRY_RETAIL | App User: INDUSTRY_RETAIL_APP)
# ============================================================================

_RETAIL_ALIAS_MAP: Dict[str, str] = {
    "WALMART": "WMT",
    "WMT": "WMT",
    "AMAZON": "AMZN",
    "AMZN": "AMZN",
    "COSTCO": "COST",
    "COSTCO WHOLESALE": "COST",
    "COST": "COST",
    "KROGER": "KR",
    "KR": "KR",
    "HOME DEPOT": "HD",
    "THE HOME DEPOT": "HD",
    "HD": "HD",
    "CVS": "CVS",
    "CVS HEALTH": "CVS",
    "WALGREENS": "WBA",
    "WALGREENS BOOTS ALLIANCE": "WBA",
    "WBA": "WBA",
    "TARGET": "TGT",
    "TGT": "TGT",
    "LOWES": "LOW",
    "LOWE'S": "LOW",
    "LOWE'S COMPANIES": "LOW",
    "LOW": "LOW",
    "ALBERTSONS": "ACI",
    "ALBERTSONS COMPANIES": "ACI",
    "ACI": "ACI",
    "APPLE": "AAPL",
    "APPLE INC": "AAPL",
    "APPLE INC.": "AAPL",
    "AAPL": "AAPL",
    "PUBLIX": "PUBLIX",
    "PUBLIX SUPER MARKETS": "PUBLIX",
    "AHOLD DELHAIZE": "ADUSA",
    "AHOLD DELHAIZE USA": "ADUSA",
    "ADUSA": "ADUSA",
    "ALDI": "ALDI",
    "ALDI U.S.": "ALDI",
    "ALDI US": "ALDI",
    "TJX": "TJX",
    "TJX COMPANIES": "TJX",
    "TJ MAXX": "TJX",
    "HEB": "HEB",
    "H-E-B": "HEB",
    "DOLLAR GENERAL": "DG",
    "DG": "DG",
    "BEST BUY": "BBY",
    "BBY": "BBY",
    "ACE HARDWARE": "ACE",
    "ACE": "ACE",
    "MACYS": "MACYS",
    "MACY'S": "MACYS",
    "MACY'S INC.": "MACYS",
}


def _resolve_retail_company_id(company_or_name: Optional[str]) -> Optional[str]:
    """Normalize a retail company ticker or name to `COMPANY_ID`."""
    if not company_or_name or not company_or_name.strip():
        return None
    cleaned = company_or_name.strip().upper()
    if cleaned in _RETAIL_ALIAS_MAP:
        return _RETAIL_ALIAS_MAP[cleaned]
    for alias, code in _RETAIL_ALIAS_MAP.items():
        if alias in cleaned or cleaned in alias:
            return code
    return cleaned


# ============================================================================
# Section 4: INDUSTRY_RETAIL Domain Tools (Top 20 US Retail Leaders — BaseDB)
# ============================================================================
def list_retail_schema_tables_and_counts() -> Dict[str, Any]:
    """List all US Retail tables and views in `INDUSTRY_RETAIL` on Oracle AI Database BaseDB and their live row counts."""
    engine = get_db_engine(schema="INDUSTRY_RETAIL")
    counts: Dict[str, int] = {}
    for table in RETAIL_CORE_TABLES:
        res = engine.execute_query(f"SELECT COUNT(*) AS CNT FROM {table}", max_rows=1)
        rows = res.get("rows", [])
        counts[table] = int(rows[0].get("CNT", 0)) if rows else 0

    pdb_name = (engine.profile.service_name or "PDB1").split(".")[0].upper()
    return {
        "status": "success",
        "schema": "INDUSTRY_RETAIL",
        "database_platform": "Oracle AI Database 26ai Base Database (BaseDB)",
        "instance_id": engine.profile.adb_instance_id or engine.profile.name,
        "pdb_name": pdb_name,
        "connected_user": engine.profile.username,
        "connection_profile": engine.profile.name,
        "topology": engine.profile.topology,
        "db_version": engine.profile.db_version,
        "runtime_engine": engine._active_engine_type,
        "table_row_counts": counts,
        "total_rows": sum(counts.values()),
        "views": ["RETAIL_COMPANY_360_SUMMARY_V", "RETAIL_PRODUCT_PERFORMANCE_V"],
    }


def describe_retail_table_schema(table_name: str) -> Dict[str, Any]:
    """Return column names and sample rows for a specified `INDUSTRY_RETAIL` table or view."""
    clean_table = table_name.strip().upper()
    allowed = set(
        RETAIL_CORE_TABLES
        + ["RETAIL_COMPANY_360_SUMMARY_V", "RETAIL_PRODUCT_PERFORMANCE_V"]
    )
    if clean_table not in allowed:
        return {
            "status": "error",
            "message": f"Unknown retail table '{table_name}'. Allowed tables/views: {sorted(allowed)}",
        }
    engine = get_db_engine(schema="INDUSTRY_RETAIL")
    sample = engine.execute_query(
        f"SELECT * FROM {clean_table} FETCH FIRST 5 ROWS ONLY", max_rows=5
    )
    pdb_name = (engine.profile.service_name or "PDB1").split(".")[0].upper()
    return {
        "status": "success",
        "schema": "INDUSTRY_RETAIL",
        "database_platform": "Oracle AI Database 26ai Base Database (BaseDB)",
        "instance_id": engine.profile.adb_instance_id or engine.profile.name,
        "pdb_name": pdb_name,
        "table_name": clean_table,
        "columns": sample.get("columns", []),
        "sample_rows": sample.get("rows", []),
    }


def execute_read_only_retail_sql(sql_query: str, max_rows: int = 200) -> Dict[str, Any]:
    """Execute a validated read-only SELECT query against the `INDUSTRY_RETAIL` schema."""
    cleaned, err = _validate_read_only_sql(
        sql_query,
        "execute_read_only_retail_sql",
        dml_hint="Use `update_retail_company_or_product` for governed updates.",
    )
    if err:
        return err
    engine = get_db_engine(schema="INDUSTRY_RETAIL")
    return engine.execute_query(cleaned, max_rows=min(max(1, int(max_rows)), 1000))


def query_retail_analytics_summary(
    category: str,
    company_id: Optional[str] = None,
    fiscal_year: int = 2024,
    top_n: int = 25,
) -> Dict[str, Any]:
    """Run curated analytical queries across the Top 20 US Retailers in `INDUSTRY_RETAIL`.

    Supported `category` values:
      - `company_financials_ranking`       : Revenue, e-commerce share, gross/net margins, total debt, FCF, and market cap
      - `store_footprint_and_locations`    : Store counts, formats, square footage, sales per sq ft, and foot traffic by state/region
      - `employee_demographics_and_salaries`: Employee counts, ages/cohorts, gender/diversity %, and salary ranges per position
      - `top_and_not_selling_products`     : Top-selling, steady-selling, and not-selling products with revenue, margin, sell-through, and return rate
      - `regional_demand_hotspots`         : Regions with the highest consumer demand index, revenue share, and online vs in-store split
      - `buyer_types_and_personas`         : Buyer segments, generation cohorts, income tiers, basket size, and preferred channels
      - `campaigns_and_annual_sales`       : Marketing campaigns, ad spend, ROAS, and number of times retailers hold sales annually
    """
    engine = get_db_engine(schema="INDUSTRY_RETAIL")
    cat = category.strip().lower()
    resolved_comp = _resolve_retail_company_id(company_id)
    limit = min(max(1, int(top_n)), 100)
    params: Dict[str, Any] = {}
    comp_filter = ""
    if resolved_comp:
        params["cid"] = resolved_comp
        comp_filter = " AND company_id = :cid "

    if cat == "company_financials_ranking":
        params["fy"] = int(fiscal_year)
        comp_f_join = " AND c.company_id = :cid " if resolved_comp else ""
        sql = f"""
        SELECT
            c.company_id,
            c.company_name,
            c.retail_segment,
            c.total_us_stores,
            c.total_employees,
            c.annual_sales_events_count,
            c.ecommerce_share_pct,
            f.fiscal_year,
            f.revenue_usd_millions,
            f.ecommerce_revenue_usd_millions,
            f.gross_margin_pct,
            f.operating_income_usd_millions,
            f.net_income_usd_millions,
            f.total_debt_usd_millions,
            f.free_cash_flow_usd_millions,
            f.same_store_sales_growth_pct,
            f.market_cap_usd_billions
        FROM RETAIL_COMPANIES c
        JOIN RETAIL_FINANCIALS f
          ON c.company_id = f.company_id
        WHERE f.fiscal_year = :fy
          AND f.fiscal_period = 'FY'
          {comp_f_join}
        ORDER BY f.revenue_usd_millions DESC
        FETCH FIRST {limit} ROWS ONLY
        """
    elif cat == "store_footprint_and_locations":
        sql = f"""
        SELECT
            company_id,
            company_name,
            state_code,
            state_name,
            us_region,
            primary_metro_area,
            store_format,
            store_count,
            avg_store_sqft,
            distribution_centers_in_state,
            avg_annual_store_revenue_millions,
            sales_per_sqft_usd,
            annual_foot_traffic_millions
        FROM RETAIL_STORES_LOCATIONS
        WHERE 1=1
          {comp_filter}
        ORDER BY store_count DESC, sales_per_sqft_usd DESC
        FETCH FIRST {limit} ROWS ONLY
        """
    elif cat == "employee_demographics_and_salaries":
        sql = f"""
        SELECT
            company_id,
            company_name,
            position_title,
            position_category,
            department,
            headcount_estimate,
            avg_age,
            age_range_18_24_pct,
            age_range_25_34_pct,
            age_range_35_49_pct,
            age_range_50_plus_pct,
            female_pct,
            male_pct,
            diverse_underrepresented_pct,
            salary_min_usd,
            salary_max_usd,
            salary_median_usd,
            hourly_wage_avg_usd,
            annual_turnover_rate_pct
        FROM RETAIL_EMPLOYEES_DEMOGRAPHICS
        WHERE 1=1
          {comp_filter}
        ORDER BY headcount_estimate DESC
        FETCH FIRST {limit} ROWS ONLY
        """
    elif cat == "top_and_not_selling_products":
        sql = f"""
        SELECT
            company_id,
            company_name,
            sku_code,
            product_name,
            brand_name,
            product_category,
            selling_status,
            unit_price_usd,
            gross_margin_pct,
            annual_units_sold_thousands,
            annual_revenue_usd_millions,
            sell_through_rate_pct,
            return_rate_pct,
            customer_rating,
            top_demand_region,
            markdown_pct
        FROM RETAIL_PRODUCTS
        WHERE 1=1
          {comp_filter}
        ORDER BY annual_revenue_usd_millions DESC
        FETCH FIRST {limit} ROWS ONLY
        """
    elif cat == "regional_demand_hotspots":
        sql = f"""
        SELECT
            company_id,
            company_name,
            us_region,
            census_division,
            top_metro_market,
            fiscal_year,
            demand_index_score,
            demand_rank,
            regional_revenue_share_pct,
            regional_revenue_usd_millions,
            yoy_demand_growth_pct,
            online_revenue_share_pct,
            instore_revenue_share_pct,
            top_product_category,
            slowest_product_category,
            avg_basket_size_usd
        FROM RETAIL_REGIONAL_DEMAND
        WHERE 1=1
          {comp_filter}
        ORDER BY demand_index_score DESC, regional_revenue_usd_millions DESC
        FETCH FIRST {limit} ROWS ONLY
        """
    elif cat == "buyer_types_and_personas":
        sql = f"""
        SELECT
            company_id,
            company_name,
            buyer_type_name,
            generation_cohort,
            age_bracket,
            household_income_tier,
            share_of_customer_base_pct,
            share_of_total_spend_pct,
            avg_transaction_value_usd,
            annual_visits_or_orders,
            annual_spend_per_buyer_usd,
            preferred_channel,
            loyalty_member_penetration_pct,
            price_sensitivity_level,
            top_purchased_category
        FROM RETAIL_BUYER_SEGMENTS
        WHERE 1=1
          {comp_filter}
        ORDER BY annual_spend_per_buyer_usd DESC
        FETCH FIRST {limit} ROWS ONLY
        """
    elif cat == "campaigns_and_annual_sales":
        sql = f"""
        SELECT
            company_id,
            company_name,
            campaign_name,
            campaign_year,
            season_or_holiday,
            sale_event_type,
            annual_sales_frequency,
            marketing_channel,
            ad_spend_usd_millions,
            attributed_revenue_usd_millions,
            roas_multiplier,
            conversion_rate_pct,
            avg_discount_pct,
            target_buyer_segment
        FROM RETAIL_CAMPAIGNS_MARKETING
        WHERE 1=1
          {comp_filter}
        ORDER BY attributed_revenue_usd_millions DESC
        FETCH FIRST {limit} ROWS ONLY
        """
    else:
        return {
            "status": "error",
            "message": (
                f"Unsupported retail category '{category}'. Choose from: "
                "company_financials_ranking, store_footprint_and_locations, "
                "employee_demographics_and_salaries, top_and_not_selling_products, "
                "regional_demand_hotspots, buyer_types_and_personas, campaigns_and_annual_sales."
            ),
        }

    res = engine.execute_query(sql, params=params, max_rows=limit)
    res["category"] = cat
    res["resolved_company_id"] = resolved_comp
    return res


def update_retail_company_or_product(
    company_id: str,
    new_us_store_count: Optional[int] = None,
    new_annual_sales_events_count: Optional[int] = None,
    product_sku: Optional[str] = None,
    new_selling_status: Optional[str] = None,
    new_unit_price_usd: Optional[float] = None,
) -> Dict[str, Any]:
    """Governed DML tool to update a retailer's store count, annual sales frequency, or product status/price in `INDUSTRY_RETAIL` with audit logging."""
    cid = _resolve_retail_company_id(company_id) or company_id.strip().upper()
    engine = get_db_engine(schema="INDUSTRY_RETAIL")
    comp_res = engine.execute_query(
        "SELECT * FROM RETAIL_COMPANIES WHERE company_id = :cid",
        params={"cid": cid},
        max_rows=1,
    )
    if not comp_res.get("rows"):
        return {"status": "error", "message": f"Retail company '{cid}' not found in RETAIL_COMPANIES."}

    comp_before = comp_res["rows"][0]
    comp_after = dict(comp_before)
    dml_list: List[Tuple[str, Dict[str, Any]]] = []
    before_snap: Dict[str, Any] = {"company": comp_before}
    after_snap: Dict[str, Any] = {"company": comp_after}

    if new_us_store_count is not None or new_annual_sales_events_count is not None:
        store_val = int(new_us_store_count) if new_us_store_count is not None else comp_before.get("TOTAL_US_STORES")
        sales_val = (
            int(new_annual_sales_events_count)
            if new_annual_sales_events_count is not None
            else comp_before.get("ANNUAL_SALES_EVENTS_COUNT")
        )
        dml_list.append(
            (
                """
                UPDATE RETAIL_COMPANIES
                   SET total_us_stores = :total_us_stores,
                       annual_sales_events_count = :annual_sales_events_count
                 WHERE company_id = :cid
                """,
                {
                    "total_us_stores": store_val,
                    "annual_sales_events_count": sales_val,
                    "cid": cid,
                },
            )
        )
        comp_after["TOTAL_US_STORES"] = store_val
        comp_after["ANNUAL_SALES_EVENTS_COUNT"] = sales_val

    if product_sku and (new_selling_status is not None or new_unit_price_usd is not None):
        sku = product_sku.strip().upper()
        prod_res = engine.execute_query(
            "SELECT * FROM RETAIL_PRODUCTS WHERE company_id = :cid AND UPPER(sku_code) = :sku",
            params={"cid": cid, "sku": sku},
            max_rows=1,
        )
        if not prod_res.get("rows"):
            return {"status": "error", "message": f"Product SKU '{sku}' for company '{cid}' not found in RETAIL_PRODUCTS."}
        prod_before = prod_res["rows"][0]
        prod_after = dict(prod_before)
        status_val = new_selling_status.strip().upper() if new_selling_status else prod_before.get("SELLING_STATUS")
        price_val = float(new_unit_price_usd) if new_unit_price_usd is not None else prod_before.get("UNIT_PRICE_USD")
        dml_list.append(
            (
                """
                UPDATE RETAIL_PRODUCTS
                   SET selling_status = :selling_status,
                       unit_price_usd = :unit_price_usd
                 WHERE product_id = :pid
                """,
                {
                    "selling_status": status_val,
                    "unit_price_usd": price_val,
                    "pid": prod_before["PRODUCT_ID"],
                },
            )
        )
        prod_after["SELLING_STATUS"] = status_val
        prod_after["UNIT_PRICE_USD"] = price_val
        before_snap["product"] = prod_before
        after_snap["product"] = prod_after

    if not dml_list:
        return {"status": "error", "message": "Provide at least one company or product attribute to update."}

    return engine.execute_dml_with_audit(
        operation_type="UPDATE_RETAIL_ENTITY",
        target_table="RETAIL_COMPANIES / RETAIL_PRODUCTS",
        target_pk=cid,
        summary_description=f"Updated retail metrics for {comp_before.get('COMPANY_NAME')} ({cid})",
        dml_statements=dml_list,
        before_snapshot=before_snap,
        after_snapshot=after_snap,
    )


# ============================================================================
# INDUSTRY_BANKING Tools (Admin: INDUSTRY_BANKING | App User: INDUSTRY_BANKING_APP)
# ============================================================================

_BANKING_ALIAS_MAP: Dict[str, str] = {
    "JPMORGAN": "JPM",
    "JPMORGAN CHASE": "JPM",
    "CHASE": "JPM",
    "JPM": "JPM",
    "BANK OF AMERICA": "BAC",
    "BOFA": "BAC",
    "BAC": "BAC",
    "CITIGROUP": "C",
    "CITIBANK": "C",
    "CITI": "C",
    "C": "C",
    "WELLS FARGO": "WFC",
    "WFC": "WFC",
    "GOLDMAN SACHS": "GS",
    "GS": "GS",
    "MORGAN STANLEY": "MS",
    "MS": "MS",
    "US BANK": "USB",
    "U.S. BANK": "USB",
    "U.S. BANCORP": "USB",
    "USB": "USB",
    "PNC": "PNC",
    "PNC BANK": "PNC",
    "TRUIST": "TFC",
    "TFC": "TFC",
    "CAPITAL ONE": "COF",
    "COF": "COF",
    "TD BANK": "TD",
    "TD": "TD",
    "BNY MELLON": "BK",
    "BANK OF NEW YORK MELLON": "BK",
    "BK": "BK",
    "STATE STREET": "STT",
    "STT": "STT",
    "CITIZENS": "CFG",
    "CITIZENS BANK": "CFG",
    "CFG": "CFG",
    "FIRST CITIZENS": "FCNCA",
    "FCNCA": "FCNCA",
    "FIFTH THIRD": "FITB",
    "FITB": "FITB",
    "M&T BANK": "MTB",
    "MTB": "MTB",
    "ALLY": "ALLY",
    "ALLY BANK": "ALLY",
    "KEYBANK": "KEY",
    "KEYCORP": "KEY",
    "KEY": "KEY",
    "HUNTINGTON": "HBAN",
    "HBAN": "HBAN",
    "AMERICAN EXPRESS": "AXP",
    "AMEX": "AXP",
    "AXP": "AXP",
    "REGIONS": "RF",
    "REGIONS BANK": "RF",
    "RF": "RF",
    "NORTHERN TRUST": "NTRS",
    "NTRS": "NTRS",
    "DISCOVER": "DFS",
    "DFS": "DFS",
    "SANTANDER": "SAN",
    "SAN": "SAN",
    "BMO": "BMO",
    "HSBC": "HSBC",
    "ZIONS": "ZION",
    "ZION": "ZION",
    "COMERICA": "CMA",
    "CMA": "CMA",
    "FIRST HORIZON": "FHN",
    "FHN": "FHN",
}


def _resolve_bank_id(bank_or_name: Optional[str]) -> Optional[str]:
    """Normalize a bank name or ticker to `BANK_ID`."""
    if not bank_or_name or not bank_or_name.strip():
        return None
    cleaned = bank_or_name.strip().upper()
    if cleaned in _BANKING_ALIAS_MAP:
        return _BANKING_ALIAS_MAP[cleaned]
    for alias, code in _BANKING_ALIAS_MAP.items():
        if len(alias) >= 4 and (alias in cleaned or cleaned in alias):
            return code
    return cleaned


def list_banking_schema_tables_and_counts() -> Dict[str, Any]:
    """List all US Banking tables and views in `INDUSTRY_BANKING` (connected as `INDUSTRY_BANKING_APP`) and their row counts."""
    engine = get_db_engine(schema="INDUSTRY_BANKING")
    counts: Dict[str, int] = {}
    for table in BANKING_CORE_TABLES:
        res = engine.execute_query(f"SELECT COUNT(*) AS CNT FROM {table}", max_rows=1)
        rows = res.get("rows", [])
        counts[table] = int(rows[0].get("CNT", 0)) if rows else 0

    return {
        "status": "success",
        "schema": "INDUSTRY_BANKING",
        "connected_user": engine.profile.username,
        "connection_profile": engine.profile.name,
        "topology": engine.profile.topology,
        "db_version": engine.profile.db_version,
        "runtime_engine": engine._active_engine_type,
        "table_row_counts": counts,
        "views": ["BANKING_INSTITUTION_360_V", "BANKING_PRODUCT_PORTFOLIO_V"],
    }


def describe_banking_table_schema(table_name: str) -> Dict[str, Any]:
    """Return column names and sample rows for a specified `INDUSTRY_BANKING` table or view."""
    clean_table = table_name.strip().upper()
    allowed = set(
        BANKING_CORE_TABLES
        + ["BANKING_INSTITUTION_360_V", "BANKING_PRODUCT_PORTFOLIO_V"]
    )
    if clean_table not in allowed:
        return {
            "status": "error",
            "message": f"Unknown banking table '{table_name}'. Allowed tables/views: {sorted(allowed)}",
        }
    engine = get_db_engine(schema="INDUSTRY_BANKING")
    sample = engine.execute_query(
        f"SELECT * FROM {clean_table} FETCH FIRST 5 ROWS ONLY", max_rows=5
    )
    return {
        "status": "success",
        "schema": "INDUSTRY_BANKING",
        "table_name": clean_table,
        "columns": sample.get("columns", []),
        "sample_rows": sample.get("rows", []),
    }


def execute_read_only_banking_sql(sql_query: str, max_rows: int = 200) -> Dict[str, Any]:
    """Execute a validated read-only SELECT query against the `INDUSTRY_BANKING` schema."""
    cleaned, err = _validate_read_only_sql(
        sql_query,
        "execute_read_only_banking_sql",
        dml_hint="Use `update_banking_institution_or_product` for governed updates.",
    )
    if err:
        return err
    engine = get_db_engine(schema="INDUSTRY_BANKING")
    return engine.execute_query(cleaned, max_rows=min(max(1, int(max_rows)), 1000))


def query_banking_analytics_summary(
    category: str,
    bank_id: Optional[str] = None,
    fiscal_year: int = 2024,
    top_n: int = 25,
) -> Dict[str, Any]:
    """Run curated analytical queries across the Top 50 US Banks in `INDUSTRY_BANKING`.

    Supported `category` values:
      - `top_banks_by_assets_and_financials`: Top 50 US banks ranked by consolidated assets, deposits, loans, revenue, NII, net income, CET1, NIM, ROE
      - `bank_history_and_founders`         : Founding year, founders, HQ city/state, charter type, and landmark M&A milestones
      - `city_locations_and_deposit_share`  : Branch networks, ATMs, local deposits, and deposit market share across US cities
      - `employees_and_average_salaries`    : Employee counts, average base salaries, salary ranges, bonuses, and total comp by role/division
      - `products_and_services_portfolio`   : Consumer, commercial, wealth, and treasury banking products, APY/rates, balances, and revenue
      - `client_segments_and_wealth`        : Retail, affluent, HNW private bank, SMB, commercial, and institutional client segments
    """
    engine = get_db_engine(schema="INDUSTRY_BANKING")
    cat = category.strip().lower()
    resolved_bank = _resolve_bank_id(bank_id)
    limit = min(max(1, int(top_n)), 100)
    params: Dict[str, Any] = {}
    bank_filter = ""
    if resolved_bank:
        params["bid"] = resolved_bank
        bank_filter = " AND bank_id = :bid "

    if cat == "top_banks_by_assets_and_financials":
        params["fy"] = int(fiscal_year)
        join_filter = " AND b.bank_id = :bid " if resolved_bank else ""
        sql = f"""
        SELECT
            b.us_asset_rank,
            b.bank_id,
            b.bank_name,
            b.holding_company_name,
            b.bank_tier,
            b.hq_city,
            b.hq_state,
            b.founded_year,
            b.founders,
            b.total_assets_usd_billions,
            b.total_deposits_usd_billions,
            b.total_loans_usd_billions,
            b.us_branch_count,
            b.total_employees,
            b.avg_employee_salary_usd,
            f.fiscal_year,
            f.total_revenue_usd_millions,
            f.net_interest_income_usd_millions,
            f.net_income_usd_millions,
            f.cet1_capital_ratio_pct,
            f.net_interest_margin_pct,
            f.return_on_equity_pct,
            f.efficiency_ratio_pct,
            f.market_cap_usd_billions
        FROM BANKING_INSTITUTIONS b
        JOIN BANKING_FINANCIALS f
          ON b.bank_id = f.bank_id
        WHERE f.fiscal_year = :fy
          AND f.fiscal_period = 'FY'
          {join_filter}
        ORDER BY b.us_asset_rank ASC
        FETCH FIRST {limit} ROWS ONLY
        """
    elif cat == "bank_history_and_founders":
        sql = f"""
        SELECT
            bank_id,
            bank_name,
            event_year,
            event_type,
            headline_title,
            counterparty_or_predecessor,
            deal_value_usd_billions,
            founders_or_key_leaders,
            city,
            state_code,
            historical_impact_summary
        FROM BANKING_HISTORY_MILESTONES
        WHERE 1=1
          {bank_filter}
        ORDER BY event_year ASC, bank_id ASC
        FETCH FIRST {limit} ROWS ONLY
        """
    elif cat == "city_locations_and_deposit_share":
        sql = f"""
        SELECT
            bank_id,
            bank_name,
            city,
            state_code,
            us_region,
            metro_area,
            location_type,
            branch_count_in_market,
            atm_count_in_market,
            local_deposits_usd_millions,
            deposit_market_share_pct,
            local_employees_estimate
        FROM BANKING_LOCATIONS_CITIES
        WHERE 1=1
          {bank_filter}
        ORDER BY local_deposits_usd_millions DESC
        FETCH FIRST {limit} ROWS ONLY
        """
    elif cat == "employees_and_average_salaries":
        sql = f"""
        SELECT
            bank_id,
            bank_name,
            position_title,
            division_department,
            seniority_level,
            headcount_estimate,
            avg_age,
            female_pct,
            diverse_representation_pct,
            salary_min_usd,
            salary_max_usd,
            avg_base_salary_usd,
            avg_annual_bonus_usd,
            total_comp_avg_usd,
            remote_hybrid_policy
        FROM BANKING_EMPLOYEES_SALARIES
        WHERE 1=1
          {bank_filter}
        ORDER BY total_comp_avg_usd DESC
        FETCH FIRST {limit} ROWS ONLY
        """
    elif cat == "products_and_services_portfolio":
        sql = f"""
        SELECT
            bank_id,
            bank_name,
            product_code,
            product_name,
            service_line,
            product_category,
            adoption_status,
            interest_rate_or_apy_pct,
            annual_fee_usd,
            active_accounts_thousands,
            portfolio_balance_usd_billions,
            annual_fee_or_interest_rev_millions,
            digital_origination_pct,
            customer_satisfaction_score
        FROM BANKING_PRODUCTS_SERVICES
        WHERE 1=1
          {bank_filter}
        ORDER BY annual_fee_or_interest_rev_millions DESC
        FETCH FIRST {limit} ROWS ONLY
        """
    elif cat == "client_segments_and_wealth":
        sql = f"""
        SELECT
            bank_id,
            bank_name,
            segment_name,
            client_type,
            total_clients_thousands,
            share_of_deposits_pct,
            avg_relationship_balance_usd,
            products_per_client,
            digital_mobile_active_pct,
            annual_revenue_per_client_usd,
            net_promoter_score
        FROM BANKING_CLIENT_SEGMENTS
        WHERE 1=1
          {bank_filter}
        ORDER BY avg_relationship_balance_usd DESC
        FETCH FIRST {limit} ROWS ONLY
        """
    else:
        return {
            "status": "error",
            "message": (
                f"Unsupported banking category '{category}'. Choose from: "
                "top_banks_by_assets_and_financials, bank_history_and_founders, "
                "city_locations_and_deposit_share, employees_and_average_salaries, "
                "products_and_services_portfolio, client_segments_and_wealth."
            ),
        }

    res = engine.execute_query(sql, params=params, max_rows=limit)
    res["category"] = cat
    res["resolved_bank_id"] = resolved_bank
    return res


def update_banking_institution_or_product(
    bank_id: str,
    new_branch_count: Optional[int] = None,
    new_avg_employee_salary_usd: Optional[float] = None,
    product_code: Optional[str] = None,
    new_interest_rate_or_apy_pct: Optional[float] = None,
) -> Dict[str, Any]:
    """Governed DML tool to update a bank's branch count, average employee salary, or product APY/rate in `INDUSTRY_BANKING` with audit logging."""
    bid = _resolve_bank_id(bank_id) or bank_id.strip().upper()
    engine = get_db_engine(schema="INDUSTRY_BANKING")
    bank_res = engine.execute_query(
        "SELECT * FROM BANKING_INSTITUTIONS WHERE bank_id = :bid",
        params={"bid": bid},
        max_rows=1,
    )
    if not bank_res.get("rows"):
        return {"status": "error", "message": f"Bank '{bid}' not found in BANKING_INSTITUTIONS."}

    bank_before = bank_res["rows"][0]
    bank_after = dict(bank_before)
    dml_list: List[Tuple[str, Dict[str, Any]]] = []
    before_snap: Dict[str, Any] = {"institution": bank_before}
    after_snap: Dict[str, Any] = {"institution": bank_after}

    if new_branch_count is not None or new_avg_employee_salary_usd is not None:
        branch_val = int(new_branch_count) if new_branch_count is not None else bank_before.get("US_BRANCH_COUNT")
        sal_val = (
            float(new_avg_employee_salary_usd)
            if new_avg_employee_salary_usd is not None
            else bank_before.get("AVG_EMPLOYEE_SALARY_USD")
        )
        dml_list.append(
            (
                """
                UPDATE BANKING_INSTITUTIONS
                   SET us_branch_count = :us_branch_count,
                       avg_employee_salary_usd = :avg_employee_salary_usd
                 WHERE bank_id = :bid
                """,
                {
                    "us_branch_count": branch_val,
                    "avg_employee_salary_usd": sal_val,
                    "bid": bid,
                },
            )
        )
        bank_after["US_BRANCH_COUNT"] = branch_val
        bank_after["AVG_EMPLOYEE_SALARY_USD"] = sal_val

    if product_code and new_interest_rate_or_apy_pct is not None:
        pcode = product_code.strip().upper()
        prod_res = engine.execute_query(
            "SELECT * FROM BANKING_PRODUCTS_SERVICES WHERE bank_id = :bid AND UPPER(product_code) = :pcode",
            params={"bid": bid, "pcode": pcode},
            max_rows=1,
        )
        if not prod_res.get("rows"):
            return {
                "status": "error",
                "message": f"Product code '{pcode}' for bank '{bid}' not found in BANKING_PRODUCTS_SERVICES.",
            }
        prod_before = prod_res["rows"][0]
        prod_after = dict(prod_before)
        rate_val = float(new_interest_rate_or_apy_pct)
        dml_list.append(
            (
                """
                UPDATE BANKING_PRODUCTS_SERVICES
                   SET interest_rate_or_apy_pct = :rate_val
                 WHERE product_id = :pid
                """,
                {"rate_val": rate_val, "pid": prod_before["PRODUCT_ID"]},
            )
        )
        prod_after["INTEREST_RATE_OR_APY_PCT"] = rate_val
        before_snap["product"] = prod_before
        after_snap["product"] = prod_after

    if not dml_list:
        return {"status": "error", "message": "Provide at least one bank or product attribute to update."}

    return engine.execute_dml_with_audit(
        operation_type="UPDATE_BANKING_ENTITY",
        target_table="BANKING_INSTITUTIONS / BANKING_PRODUCTS_SERVICES",
        target_pk=bid,
        summary_description=f"Updated banking metrics for {bank_before.get('BANK_NAME')} ({bid})",
        dml_statements=dml_list,
        before_snapshot=before_snap,
        after_snapshot=after_snap,
    )


# ============================================================================
# Section 6: INDUSTRY_HEALTHCARE Domain Tools (Top 25 US Healthcare Systems — GCE)
# ============================================================================

_HEALTHCARE_ALIAS_MAP: Dict[str, str] = {
    "UNITEDHEALTH": "UNH",
    "UNITEDHEALTH GROUP": "UNH",
    "OPTUM": "UNH",
    "OPTUM HEALTH": "UNH",
    "UNH": "UNH",
    "CVS": "CVS",
    "CVS HEALTH": "CVS",
    "AETNA": "CVS",
    "OAK STREET HEALTH": "CVS",
    "ELEVANCE": "ELV",
    "ELEVANCE HEALTH": "ELV",
    "ANTHEM": "ELV",
    "CARELON": "ELV",
    "ELV": "ELV",
    "CIGNA": "CI",
    "THE CIGNA GROUP": "CI",
    "EVERNORTH": "CI",
    "CI": "CI",
    "CENTENE": "CNC",
    "CENTENE CORPORATION": "CNC",
    "CNC": "CNC",
    "HUMANA": "HUM",
    "CENTERWELL": "HUM",
    "HUM": "HUM",
    "KAISER": "KP",
    "KAISER PERMANENTE": "KP",
    "KP": "KP",
    "HCA": "HCA",
    "HCA HEALTHCARE": "HCA",
    "COMMONSPIRIT": "CSH",
    "COMMONSPIRIT HEALTH": "CSH",
    "DIGNITY HEALTH": "CSH",
    "CSH": "CSH",
    "ASCENSION": "ASC",
    "ASCENSION HEALTH": "ASC",
    "ASC": "ASC",
    "ADVOCATE": "ADV",
    "ADVOCATE HEALTH": "ADV",
    "ATRIUM HEALTH": "ADV",
    "ADV": "ADV",
    "PROVIDENCE": "PROV",
    "PROVIDENCE ST. JOSEPH": "PROV",
    "PROV": "PROV",
    "UPMC": "UPMC",
    "UNIVERSITY OF PITTSBURGH MEDICAL CENTER": "UPMC",
    "TRINITY": "TRIN",
    "TRINITY HEALTH": "TRIN",
    "TRIN": "TRIN",
    "TENET": "THC",
    "TENET HEALTHCARE": "THC",
    "USPI": "THC",
    "THC": "THC",
    "MAYO": "MAYO",
    "MAYO CLINIC": "MAYO",
    "SUTTER": "SUTTER",
    "SUTTER HEALTH": "SUTTER",
    "MASS GENERAL": "MGB",
    "MASS GENERAL BRIGHAM": "MGB",
    "MGB": "MGB",
    "NORTHWELL": "NORTH",
    "NORTHWELL HEALTH": "NORTH",
    "NORTH": "NORTH",
    "CLEVELAND CLINIC": "CLEV",
    "CLEV": "CLEV",
    "UNIVERSAL HEALTH": "UHS",
    "UNIVERSAL HEALTH SERVICES": "UHS",
    "UHS": "UHS",
    "BAYLOR": "BSWH",
    "BAYLOR SCOTT & WHITE": "BSWH",
    "BSWH": "BSWH",
    "INTERMOUNTAIN": "INTM",
    "INTERMOUNTAIN HEALTH": "INTM",
    "INTM": "INTM",
    "COMMUNITY HEALTH": "CYH",
    "COMMUNITY HEALTH SYSTEMS": "CYH",
    "CYH": "CYH",
    "NEWYORK-PRESBYTERIAN": "NYP",
    "NEW YORK PRESBYTERIAN": "NYP",
    "NYP": "NYP",
}


def _resolve_healthcare_org_id(org_or_name: Optional[str]) -> Optional[str]:
    """Normalize a healthcare organization name or code to `ORG_ID`."""
    if not org_or_name or not org_or_name.strip():
        return None
    cleaned = org_or_name.strip().upper()
    if cleaned in _HEALTHCARE_ALIAS_MAP:
        return _HEALTHCARE_ALIAS_MAP[cleaned]
    for alias, code in _HEALTHCARE_ALIAS_MAP.items():
        if len(alias) >= 4 and (alias in cleaned or cleaned in alias):
            return code
    return cleaned


def list_healthcare_schema_tables_and_counts() -> Dict[str, Any]:
    """List all US Healthcare tables and views in `INDUSTRY_HEALTHCARE` on Oracle Database on GCE and their row counts."""
    engine = get_db_engine(schema="INDUSTRY_HEALTHCARE")
    counts: Dict[str, int] = {}
    for table in HEALTHCARE_CORE_TABLES:
        res = engine.execute_query(f"SELECT COUNT(*) AS CNT FROM {table}", max_rows=1)
        rows = res.get("rows", [])
        counts[table] = int(rows[0].get("CNT", 0)) if rows else 0

    return {
        "status": "success",
        "schema": "INDUSTRY_HEALTHCARE",
        "connected_user": engine.profile.username,
        "connection_profile": engine.profile.name,
        "topology": engine.profile.topology,
        "db_version": engine.profile.db_version,
        "runtime_engine": engine._active_engine_type,
        "table_row_counts": counts,
        "views": ["HEALTHCARE_ORG_360_SUMMARY_V", "HEALTHCARE_SERVICE_PERFORMANCE_V"],
    }


def describe_healthcare_table_schema(table_name: str) -> Dict[str, Any]:
    """Return column names and sample rows for a specified `INDUSTRY_HEALTHCARE` table or view via Oracle DB MCP Java Toolkit (`read-query`)."""
    clean_table = table_name.strip().upper()
    allowed = set(
        HEALTHCARE_CORE_TABLES
        + ["HEALTHCARE_ORG_360_SUMMARY_V", "HEALTHCARE_SERVICE_PERFORMANCE_V"]
    )
    if clean_table not in allowed:
        return {
            "status": "error",
            "message": f"Unknown healthcare table '{table_name}'. Allowed tables/views: {sorted(allowed)}",
        }
    engine = get_db_engine(schema="INDUSTRY_HEALTHCARE")
    sample = engine.execute_query(
        f"SELECT * FROM {clean_table} FETCH FIRST 5 ROWS ONLY",
        max_rows=5,
        query_mode="adhoc_sql",
    )
    return {
        "status": "success",
        "schema": "INDUSTRY_HEALTHCARE",
        "table_name": clean_table,
        "mcp_backend": sample.get("mcp_backend", "oracle_db_mcp_java_toolkit"),
        "mcp_backend_label": sample.get("mcp_backend_label", MCP_BACKEND_LABELS["oracle_db_mcp_java_toolkit"]),
        "columns": sample.get("columns", []),
        "sample_rows": sample.get("rows", []),
    }


def execute_read_only_healthcare_sql(
    sql_query: str,
    max_rows: int = 200,
    mcp_backend: Optional[str] = None,
) -> Dict[str, Any]:
    """Execute a validated read-only SELECT query against `INDUSTRY_HEALTHCARE` on Oracle Database on GCE.

    Defaults to Oracle DB MCP Java Toolkit (`oracle_db_mcp_java_toolkit` over HTTPS TLS + Bearer Auth) for ad-hoc SQL,
    or accepts `mcp_backend` (`mcp_toolbox_cloud_run`, `oracle_db_mcp_java_toolkit`, `oracle_sqlcl_mcp`, `oracle_ords_mcp`, `gcp_managed_oracle_mcp`, `custom_fastmcp`).
    """
    cleaned, err = _validate_read_only_sql(
        sql_query,
        "execute_read_only_healthcare_sql",
        dml_hint="Use `update_healthcare_organization_or_service` for governed updates.",
    )
    if err:
        return err
    engine = get_db_engine(schema="INDUSTRY_HEALTHCARE")
    return engine.execute_query(
        cleaned,
        max_rows=min(max(1, int(max_rows)), 1000),
        query_mode="adhoc_sql",
        mcp_backend_override=mcp_backend,
    )


def query_healthcare_analytics_summary(
    category: str,
    org_id: Optional[str] = None,
    fiscal_year: int = 2024,
    top_n: int = 25,
    mcp_backend: Optional[str] = None,
) -> Dict[str, Any]:
    """Run curated analytical queries across the Top 25 US Healthcare Organizations in `INDUSTRY_HEALTHCARE`.

    Defaults to Google Cloud MCP Toolbox for Databases on Cloud Run (`mcp_toolbox_cloud_run`), or accepts
    `mcp_backend` (`mcp_toolbox_cloud_run`, `oracle_db_mcp_java_toolkit`, `oracle_sqlcl_mcp`, `oracle_ords_mcp`, `gcp_managed_oracle_mcp`, `custom_fastmcp`).

    Supported `category` values:
      - `organization_financials_ranking`       : Company financials, revenue, patient service revenue, EBITDA, net income, debt, charity care, FCF
      - `facilities_hospitals_clinics_staff`    : Number of hospitals, clinics, surgery centers, beds, doctors, nurses, locations, admissions, occupancy
      - `employee_demographics_and_salaries`    : Number of employees, roles, ages, demographics, range of salaries per position
      - `top_and_not_selling_services_operations`: Top selling services, operations, steady-selling, and not-selling (`TOP_SELLING`, `STEADY_SELLING`, `NOT_SELLING`)
      - `regional_demand_hotspots`              : Regions with the most demand, inpatient/outpatient/telehealth splits, senior population, wait times
      - `buyers_patients_and_commercial_units`  : Types of buyers, patients, payers, and commercial units
      - `campaigns_and_annual_conferences`      : Marketing campaigns, number of times they hold conferences annually, locations, attendees, CME credits, and ROI
    """
    engine = get_db_engine(schema="INDUSTRY_HEALTHCARE")
    cat = category.strip().lower()
    resolved_org = _resolve_healthcare_org_id(org_id)
    limit = min(max(1, int(top_n)), 100)
    params: Dict[str, Any] = {}
    org_filter = ""
    if resolved_org:
        params["oid"] = resolved_org
        org_filter = " AND org_id = :oid "

    if cat == "organization_financials_ranking":
        params["fy"] = int(fiscal_year)
        join_filter = " AND o.org_id = :oid " if resolved_org else ""
        sql = f"""
        SELECT
            o.us_revenue_rank,
            o.org_id,
            o.org_name,
            o.ownership_type,
            o.healthcare_sector,
            o.hq_city,
            o.hq_state,
            o.total_hospitals,
            o.total_clinics,
            o.licensed_beds,
            o.total_doctors,
            o.total_nurses,
            o.total_employees,
            o.annual_conferences_count,
            o.cms_star_rating_avg,
            f.fiscal_year,
            f.revenue_usd_millions,
            f.patient_service_rev_millions,
            f.ebitda_usd_millions,
            f.net_income_usd_millions,
            f.total_debt_usd_millions,
            f.operating_margin_pct,
            f.charity_care_usd_millions,
            f.free_cash_flow_usd_millions
        FROM HEALTHCARE_ORGANIZATIONS o
        JOIN HEALTHCARE_FINANCIALS f
          ON o.org_id = f.org_id
        WHERE f.fiscal_year = :fy
          AND f.fiscal_period = 'FY'
          {join_filter}
        ORDER BY f.revenue_usd_millions DESC
        FETCH FIRST {limit} ROWS ONLY
        """
    elif cat == "facilities_hospitals_clinics_staff":
        sql = f"""
        SELECT
            org_id,
            org_name,
            state_code,
            state_name,
            us_region,
            primary_metro_area,
            facility_network_type,
            hospitals_count,
            clinics_count,
            ambulatory_surgery_centers,
            licensed_beds_in_market,
            doctors_count,
            nurses_count,
            nurse_to_patient_ratio,
            annual_inpatient_admissions,
            annual_outpatient_visits,
            bed_occupancy_pct,
            trauma_center_level
        FROM HEALTHCARE_FACILITIES_LOCATIONS
        WHERE 1=1
          {org_filter}
        ORDER BY hospitals_count DESC, clinics_count DESC
        FETCH FIRST {limit} ROWS ONLY
        """
    elif cat == "employee_demographics_and_salaries":
        sql = f"""
        SELECT
            org_id,
            org_name,
            position_title,
            role_category,
            department,
            credential_required,
            headcount_estimate,
            avg_age,
            age_range_20_29_pct,
            age_range_30_39_pct,
            age_range_40_54_pct,
            age_range_55_plus_pct,
            female_pct,
            male_pct,
            diverse_representation_pct,
            salary_min_usd,
            salary_max_usd,
            salary_median_usd,
            hourly_wage_avg_usd,
            sign_on_bonus_avg_usd,
            annual_turnover_pct
        FROM HEALTHCARE_EMPLOYEES_DEMOGRAPHICS
        WHERE 1=1
          {org_filter}
        ORDER BY salary_median_usd DESC, headcount_estimate DESC
        FETCH FIRST {limit} ROWS ONLY
        """
    elif cat == "top_and_not_selling_services_operations":
        sql = f"""
        SELECT
            org_id,
            org_name,
            service_code,
            service_name,
            clinical_service_line,
            operation_type,
            care_setting,
            selling_status,
            avg_reimbursement_usd,
            operating_margin_pct,
            annual_procedure_volume,
            annual_revenue_usd_millions,
            or_or_unit_utilization_pct,
            readmission_rate_pct,
            hcahps_satisfaction_pct,
            top_demand_region,
            primary_buyer_type
        FROM HEALTHCARE_SERVICES_OPERATIONS
        WHERE 1=1
          {org_filter}
        ORDER BY annual_revenue_usd_millions DESC
        FETCH FIRST {limit} ROWS ONLY
        """
    elif cat == "regional_demand_hotspots":
        sql = f"""
        SELECT
            org_id,
            org_name,
            us_region,
            census_division,
            top_metro_market,
            fiscal_year,
            demand_index_score,
            demand_rank,
            regional_revenue_share_pct,
            regional_revenue_usd_millions,
            yoy_volume_growth_pct,
            inpatient_share_pct,
            outpatient_share_pct,
            telehealth_share_pct,
            top_demanded_service_line,
            slowest_service_line,
            population_65_plus_pct,
            avg_appointment_wait_days
        FROM HEALTHCARE_REGIONAL_DEMAND
        WHERE 1=1
          {org_filter}
        ORDER BY demand_index_score DESC, regional_revenue_usd_millions DESC
        FETCH FIRST {limit} ROWS ONLY
        """
    elif cat == "buyers_patients_and_commercial_units":
        sql = f"""
        SELECT
            org_id,
            org_name,
            buyer_or_patient_name,
            segment_category,
            age_or_employer_cohort,
            coverage_or_contract_tier,
            covered_lives_or_patients_k,
            share_of_volume_pct,
            share_of_revenue_pct,
            avg_episode_reimbursement_usd,
            annual_visits_per_patient,
            annual_spend_per_patient_usd,
            chronic_care_prevalence_pct,
            digital_portal_active_pct,
            collection_rate_pct,
            net_promoter_score
        FROM HEALTHCARE_BUYERS_PATIENTS_COMMERCIAL
        WHERE 1=1
          {org_filter}
        ORDER BY share_of_revenue_pct DESC, avg_episode_reimbursement_usd DESC
        FETCH FIRST {limit} ROWS ONLY
        """
    elif cat == "campaigns_and_annual_conferences":
        sql = f"""
        SELECT
            org_id,
            org_name,
            campaign_or_conference_name,
            event_year,
            event_category,
            annual_conferences_frequency,
            conference_city,
            conference_format,
            annual_attendees_count,
            cme_credits_offered,
            clinical_or_marketing_theme,
            marketing_channel,
            budget_spend_usd_millions,
            attributed_revenue_usd_millions,
            roi_multiplier,
            new_patients_or_contracts,
            target_buyer_or_patient_group
        FROM HEALTHCARE_CAMPAIGNS_CONFERENCES
        WHERE 1=1
          {org_filter}
        ORDER BY CASE WHEN event_category = 'ANNUAL_CONFERENCE' THEN 0 ELSE 1 END,
                 attributed_revenue_usd_millions DESC
        FETCH FIRST {limit} ROWS ONLY
        """
    else:
        return {
            "status": "error",
            "message": (
                f"Unsupported healthcare category '{category}'. Choose from: "
                "organization_financials_ranking, facilities_hospitals_clinics_staff, "
                "employee_demographics_and_salaries, top_and_not_selling_services_operations, "
                "regional_demand_hotspots, buyers_patients_and_commercial_units, "
                "campaigns_and_annual_conferences."
            ),
        }

    res = engine.execute_query(
        sql,
        params=params,
        max_rows=limit,
        query_mode="curated",
        mcp_backend_override=mcp_backend,
    )
    res["category"] = cat
    res["resolved_org_id"] = resolved_org
    return res


# ============================================================================
# Section 7: Dynamic Multi-MCP Backend Switching & Live Benchmarking Tools
# ============================================================================
def set_schema_mcp_backend(
    schema: str = "INDUSTRY_HEALTHCARE",
    mcp_backend: str = "mcp_toolbox_cloud_run",
) -> Dict[str, Any]:
    """Switch the active live MCP backend for a schema (`SPORTS_NFL`, `INDUSTRY_RETAIL`, `INDUSTRY_BANKING`, `INDUSTRY_HEALTHCARE`, or custom).

    Supported `mcp_backend` values:
      - `oracle_ords_mcp`            : Oracle ORDS HTTPS REST-Enabled SQL MCP (L7 WAF Inspectable, Zero SQL*Net Exposure)
      - `gcp_managed_oracle_mcp`     : Google Cloud Managed Oracle Database MCP (`oracledatabase.googleapis.com/mcp`)
      - `mcp_toolbox_cloud_run`      : Google Cloud MCP Toolbox for Databases on Cloud Run (Direct VPC Egress)
      - `custom_fastmcp`             : In-process Python FastMCP + `python-oracledb` Thin Mode
      - `oracle_db_mcp_java_toolkit` : Official Oracle DB MCP Java Toolkit (HTTPS TLS + Bearer Auth + Read-Only Allowlist)
      - `oracle_sqlcl_mcp`           : Official Oracle SQLcl MCP Server (`sql -mcp` — Optional Demo/Future Mode)
      - `both` / `default`           : Resets to the default multi-MCP routing
    """
    try:
        norm_schema = validate_oracle_identifier(schema or "INDUSTRY_HEALTHCARE", "schema")
        effective = set_runtime_schema_mcp_backend(norm_schema, mcp_backend)
    except ValueError as exc:
        return {"status": "error", "message": str(exc)}

    engine = get_db_engine(schema=norm_schema)
    probe = engine.execute_query(
        "SELECT SYS_CONTEXT('USERENV', 'CURRENT_SCHEMA') AS ACTIVE_SCHEMA, "
        "SYS_CONTEXT('USERENV', 'DB_NAME') AS DB_NAME FROM DUAL",
        max_rows=1,
        mcp_backend_override=None if mcp_backend.lower() in ("both", "default", "auto", "reset") else effective,
    )
    return {
        "status": "success",
        "schema": norm_schema,
        "requested_mcp_backend": mcp_backend,
        "active_mcp_backend": effective,
        "active_mcp_backend_label": MCP_BACKEND_LABELS.get(effective, effective),
        "live_probe": probe,
    }


def compare_mcp_backends_live(
    schema: str = "INDUSTRY_HEALTHCARE",
    sql_query: Optional[str] = None,
) -> Dict[str, Any]:
    """Execute a validated read-only query across all available MCP mechanisms for `schema` and compare latency & protocol."""
    try:
        norm_schema = validate_oracle_identifier(schema or "INDUSTRY_HEALTHCARE", "schema")
    except ValueError as exc:
        return {"status": "error", "message": str(exc)}

    default_queries = {
        "INDUSTRY_HEALTHCARE": "SELECT ORG_ID, ORG_NAME, TOTAL_HOSPITALS, TOTAL_CLINICS FROM HEALTHCARE_ORGANIZATIONS ORDER BY US_REVENUE_RANK FETCH FIRST 3 ROWS ONLY",
        "SPORTS_NFL": "SELECT TEAM_ABBR, TEAM_NAME, SUPER_BOWL_TITLES FROM NFL_TEAMS ORDER BY SUPER_BOWL_TITLES DESC FETCH FIRST 3 ROWS ONLY",
        "INDUSTRY_RETAIL": "SELECT COMPANY_ID, COMPANY_NAME, TOTAL_US_STORES, TOTAL_EMPLOYEES FROM RETAIL_COMPANIES ORDER BY TOTAL_EMPLOYEES DESC FETCH FIRST 3 ROWS ONLY",
        "INDUSTRY_BANKING": "SELECT BANK_ID, BANK_NAME, TOTAL_ASSETS_USD_BILLIONS FROM BANKING_INSTITUTIONS ORDER BY US_ASSET_RANK FETCH FIRST 3 ROWS ONLY",
    }
    raw_sql = sql_query or default_queries.get(norm_schema, "SELECT 1 AS HEALTH_CHECK FROM DUAL")
    sql, err = _validate_read_only_sql(
        raw_sql,
        "compare_mcp_backends_live",
        dml_hint="Benchmarking only permits read-only SELECT or WITH queries.",
    )
    if err:
        return err
    engine = get_db_engine(schema=norm_schema)

    backends_to_test = (
        [
            "mcp_toolbox_cloud_run",
            "oracle_db_mcp_java_toolkit",
            "oracle_ords_mcp",
            "gcp_managed_oracle_mcp",
            "custom_fastmcp",
        ]
        if norm_schema == "INDUSTRY_HEALTHCARE"
        else [
            "mcp_toolbox_cloud_run",
            "oracle_ords_mcp",
            "oracle_sqlcl_mcp",
            "gcp_managed_oracle_mcp",
            "custom_fastmcp",
        ]
        if norm_schema == "INDUSTRY_RETAIL"
        else [
            "oracle_ords_mcp",
            "gcp_managed_oracle_mcp",
            "custom_fastmcp",
            "oracle_sqlcl_mcp",
        ]
    )

    benchmarks: List[Dict[str, Any]] = []
    for b_name in backends_to_test:
        res = engine.execute_query(sql, max_rows=5, mcp_backend_override=b_name)
        benchmarks.append(
            {
                "mcp_backend": b_name,
                "label": MCP_BACKEND_LABELS.get(b_name, b_name),
                "badge": MCP_BACKEND_SHORT_BADGES.get(b_name, b_name),
                "status": res.get("status"),
                "latency_ms": res.get("latency_ms"),
                "row_count": res.get("row_count", 0),
                "sample_rows": res.get("rows", [])[:3],
                "endpoint": res.get("mcp_endpoint", "in-process python-oracledb"),
            }
        )

    return {
        "status": "success",
        "schema": norm_schema,
        "database_topology": engine.profile.topology,
        "db_version": engine.profile.db_version,
        "sql_executed": sql,
        "benchmarks": benchmarks,
    }


def update_healthcare_organization_or_service(
    org_id: str,
    new_total_hospitals: Optional[int] = None,
    new_total_clinics: Optional[int] = None,
    new_annual_conferences_count: Optional[int] = None,
    service_code: Optional[str] = None,
    new_selling_status: Optional[str] = None,
    new_avg_reimbursement_usd: Optional[float] = None,
) -> Dict[str, Any]:
    """Governed DML tool to update a healthcare organization's hospital/clinic/conference counts or clinical service status/reimbursement in `INDUSTRY_HEALTHCARE` with audit logging."""
    oid = _resolve_healthcare_org_id(org_id) or org_id.strip().upper()
    engine = get_db_engine(schema="INDUSTRY_HEALTHCARE")
    org_res = engine.execute_query(
        "SELECT * FROM HEALTHCARE_ORGANIZATIONS WHERE org_id = :oid",
        params={"oid": oid},
        max_rows=1,
    )
    if not org_res.get("rows"):
        return {"status": "error", "message": f"Healthcare organization '{oid}' not found in HEALTHCARE_ORGANIZATIONS."}

    org_before = org_res["rows"][0]
    org_after = dict(org_before)
    dml_list: List[Tuple[str, Dict[str, Any]]] = []
    before_snap: Dict[str, Any] = {"organization": org_before}
    after_snap: Dict[str, Any] = {"organization": org_after}

    if any(v is not None for v in (new_total_hospitals, new_total_clinics, new_annual_conferences_count)):
        hosp_val = int(new_total_hospitals) if new_total_hospitals is not None else org_before.get("TOTAL_HOSPITALS")
        clin_val = int(new_total_clinics) if new_total_clinics is not None else org_before.get("TOTAL_CLINICS")
        conf_val = (
            int(new_annual_conferences_count)
            if new_annual_conferences_count is not None
            else org_before.get("ANNUAL_CONFERENCES_COUNT")
        )
        dml_list.append(
            (
                """
                UPDATE HEALTHCARE_ORGANIZATIONS
                   SET total_hospitals = :total_hospitals,
                       total_clinics = :total_clinics,
                       annual_conferences_count = :annual_conferences_count
                 WHERE org_id = :oid
                """,
                {
                    "total_hospitals": hosp_val,
                    "total_clinics": clin_val,
                    "annual_conferences_count": conf_val,
                    "oid": oid,
                },
            )
        )
        org_after["TOTAL_HOSPITALS"] = hosp_val
        org_after["TOTAL_CLINICS"] = clin_val
        org_after["ANNUAL_CONFERENCES_COUNT"] = conf_val

    if service_code and (new_selling_status is not None or new_avg_reimbursement_usd is not None):
        scode = service_code.strip().upper()
        srv_res = engine.execute_query(
            "SELECT * FROM HEALTHCARE_SERVICES_OPERATIONS WHERE org_id = :oid AND UPPER(service_code) = :scode",
            params={"oid": oid, "scode": scode},
            max_rows=1,
        )
        if not srv_res.get("rows"):
            return {
                "status": "error",
                "message": f"Service code '{scode}' for organization '{oid}' not found in HEALTHCARE_SERVICES_OPERATIONS.",
            }
        srv_before = srv_res["rows"][0]
        srv_after = dict(srv_before)
        status_val = new_selling_status.strip().upper() if new_selling_status else srv_before.get("SELLING_STATUS")
        reimb_val = float(new_avg_reimbursement_usd) if new_avg_reimbursement_usd is not None else srv_before.get("AVG_REIMBURSEMENT_USD")
        dml_list.append(
            (
                """
                UPDATE HEALTHCARE_SERVICES_OPERATIONS
                   SET selling_status = :selling_status,
                       avg_reimbursement_usd = :avg_reimbursement_usd
                 WHERE service_id = :sid
                """,
                {
                    "selling_status": status_val,
                    "avg_reimbursement_usd": reimb_val,
                    "sid": srv_before["SERVICE_ID"],
                },
            )
        )
        srv_after["SELLING_STATUS"] = status_val
        srv_after["AVG_REIMBURSEMENT_USD"] = reimb_val
        before_snap["service"] = srv_before
        after_snap["service"] = srv_after

    if not dml_list:
        return {"status": "error", "message": "Provide at least one organization or service attribute to update."}

    target_tbl = (
        "HEALTHCARE_SERVICES_OPERATIONS"
        if "service" in after_snap and "organization" not in after_snap
        else "HEALTHCARE_ORGANIZATIONS"
        if "organization" in after_snap and "service" not in after_snap
        else "HEALTHCARE_ORGS_AND_SERVICES"
    )
    return engine.execute_dml_with_audit(
        operation_type="UPDATE_HEALTHCARE_ENTITY",
        target_table=target_tbl,
        target_pk=oid,
        summary_description=f"Updated healthcare metrics for {org_before.get('ORG_NAME')} ({oid})",
        dml_statements=dml_list,
        before_snapshot=before_snap,
        after_snapshot=after_snap,
    )


# ============================================================================
# Section 8: FastMCP Server Entrypoint (`python3 -m mcp_server.oracle_mcp_server`)
# ============================================================================
def create_fastmcp_server():
    """Create and configure the Universal Multi-Industry `FastMCP` server instance."""
    from fastmcp import FastMCP  # type: ignore

    mcp = FastMCP("oracle-enterprise-analytics-mcp")
    # Platform & Universal Cross-Industry Tools
    mcp.tool()(get_database_topology_and_status)
    mcp.tool()(list_industry_schema_tables_and_counts)
    mcp.tool()(execute_read_only_industry_sql)
    # Sports Analytics Tools (SPORTS_NFL)
    mcp.tool()(list_nfl_schema_tables_and_counts)
    mcp.tool()(describe_nfl_table_schema)
    mcp.tool()(execute_read_only_nfl_sql)
    mcp.tool()(query_nfl_analytics_summary)
    mcp.tool()(update_team_name)
    mcp.tool()(update_scheduled_game_or_score)
    mcp.tool()(update_player_profile_or_stats)
    mcp.tool()(delete_nfl_game)
    mcp.tool()(restore_deleted_game)
    mcp.tool()(list_recent_audit_logs)
    # US Retail Tools (INDUSTRY_RETAIL — Oracle Base Database 26ai)
    mcp.tool()(list_retail_schema_tables_and_counts)
    mcp.tool()(describe_retail_table_schema)
    mcp.tool()(execute_read_only_retail_sql)
    mcp.tool()(query_retail_analytics_summary)
    mcp.tool()(update_retail_company_or_product)
    # US Banking Tools (INDUSTRY_BANKING — Oracle Autonomous AI Database 26ai)
    mcp.tool()(list_banking_schema_tables_and_counts)
    mcp.tool()(describe_banking_table_schema)
    mcp.tool()(execute_read_only_banking_sql)
    mcp.tool()(query_banking_analytics_summary)
    mcp.tool()(update_banking_institution_or_product)
    # US Healthcare Tools (INDUSTRY_HEALTHCARE — Oracle Database on GCE)
    mcp.tool()(list_healthcare_schema_tables_and_counts)
    mcp.tool()(describe_healthcare_table_schema)
    mcp.tool()(execute_read_only_healthcare_sql)
    mcp.tool()(query_healthcare_analytics_summary)
    mcp.tool()(update_healthcare_organization_or_service)
    # Multi-MCP Control & Live Benchmarking Tools
    mcp.tool()(set_schema_mcp_backend)
    mcp.tool()(compare_mcp_backends_live)
    return mcp


if __name__ == "__main__":
    server = create_fastmcp_server()
    server.run()
