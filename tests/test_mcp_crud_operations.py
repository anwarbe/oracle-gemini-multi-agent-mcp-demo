"""End-to-end tests for Oracle MCP queries, all required DML mutations, and GEAP Model Armor."""

from __future__ import annotations

from agents.observability.geap_telemetry import get_geap_guard
from agents.subagents.chart_viz_subagent import (
    generate_nfl_category_chart_a2ui,
    pop_pending_a2ui_payloads,
)
from agents.subagents.oracle_a2a_agent import verify_oracle_marketplace_agent_auth
from mcp_server.oracle_mcp_server import (
    delete_nfl_game,
    execute_read_only_nfl_sql,
    list_recent_audit_logs,
    query_nfl_analytics_summary,
    restore_deleted_game,
    update_player_profile_or_stats,
    update_scheduled_game_or_score,
    update_team_name,
)


def test_oracle_marketplace_agent_auth_verification():
    """Verify OAuth 2.0 and schema discovery for the Marketplace Oracle AI Database Agent."""
    res = verify_oracle_marketplace_agent_auth("NFL_ANALYTICS")
    assert res["status"] == "authenticated_and_ready"
    assert res["marketplace_agent"]["immutable_by_design"] is True
    assert "dataaccess.adb.us-ashburn-1.oraclecloudapps.com" in res["marketplace_agent"]["a2a_endpoint"]
    assert res["authorized_database_context"]["authorized_tables_and_row_counts"]["NFL_GAMES"] >= 5000


def test_analytical_queries_and_a2ui_chart_generation():
    """Verify curated 20-year NFL queries and A2UI v0.9 chart generation."""
    pop_pending_a2ui_payloads()
    chart_res = generate_nfl_category_chart_a2ui(
        category="passing_leaders",
        chart_type="bar",
        season_start=2006,
        season_end=2025,
        top_n=10,
    )
    assert chart_res["status"] == "success"
    assert chart_res["row_count"] == 10
    assert chart_res["a2ui_surface_queued"] is True

    queued = pop_pending_a2ui_payloads()
    assert len(queued) == 1

    # Also verify championship_cities category and graceful SQL error recovery
    champ_res = generate_nfl_category_chart_a2ui(
        category="championship_cities",
        chart_type="bar",
        season_start=2015,
        season_end=2025,
        top_n=10,
    )
    assert champ_res["status"] == "success"
    assert champ_res["row_count"] >= 5

    # Verify Prompt 2: Kansas City championship touchdown leaders pie chart
    kc_td_res = generate_nfl_category_chart_a2ui(
        category="championship_td_leaders",
        chart_type="pie",
        season_start=2015,
        season_end=2025,
        team_abbr="Kansas City",
        top_n=10,
    )
    assert kc_td_res["status"] == "success"
    assert kc_td_res["row_count"] >= 5
    assert kc_td_res["data_preview"][0]["PLAYER_NAME"] == "Travis Kelce"
    assert kc_td_res["data_preview"][0]["TOTAL_TDS"] == 34

    bad_sql_res = execute_read_only_nfl_sql("SELECT non_existent_column FROM NFL_GAMES")
    assert bad_sql_res["status"] == "error"
    assert "schema_hint" in bad_sql_res


def test_all_required_dml_mutations_and_audit_restore():
    """Test updating team names, scheduled games, scores, attendance, player names/stats, and deleting + restoring a game."""
    # 1. Change Team Name (and revert back cleanly)
    orig_team = execute_read_only_nfl_sql("SELECT team_name FROM NFL_TEAMS WHERE team_abbr = 'KC'")["rows"][0]["TEAM_NAME"]
    upd_team = update_team_name("KC", "Kansas City Championship Chiefs")
    assert upd_team["status"] == "success"
    check_team = execute_read_only_nfl_sql("SELECT team_name FROM NFL_TEAMS WHERE team_abbr = 'KC'")["rows"][0]["TEAM_NAME"]
    assert check_team == "Kansas City Championship Chiefs"
    # Revert team name
    update_team_name("KC", orig_team)

    # 2. Change Scheduled Game Date/Time, Score, and Attendance #
    sample_game = execute_read_only_nfl_sql(
        "SELECT game_id, game_date, kickoff_time_et, home_score, away_score, attendance FROM NFL_GAMES WHERE season = 2024 FETCH FIRST 1 ROWS ONLY"
    )["rows"][0]
    gid = sample_game["GAME_ID"]

    upd_game = update_scheduled_game_or_score(
        game_id=gid,
        game_date="2024-09-08",
        kickoff_time_et="20:20",
        home_score=34,
        away_score=28,
        attendance=77777,
    )
    assert upd_game["status"] == "success"
    verify_game = execute_read_only_nfl_sql(
        f"SELECT home_score, away_score, total_points, attendance FROM NFL_GAMES WHERE game_id = '{gid}'"
    )["rows"][0]
    assert verify_game["HOME_SCORE"] == 34
    assert verify_game["AWAY_SCORE"] == 28
    assert verify_game["TOTAL_POINTS"] == 62
    assert verify_game["ATTENDANCE"] == 77777

    # Restore original game values
    update_scheduled_game_or_score(
        game_id=gid,
        game_date=sample_game["GAME_DATE"],
        kickoff_time_et=sample_game["KICKOFF_TIME_ET"],
        home_score=sample_game["HOME_SCORE"],
        away_score=sample_game["AWAY_SCORE"],
        attendance=sample_game["ATTENDANCE"],
    )

    # 3. Change Player Name and Player Statistics
    sample_stat = execute_read_only_nfl_sql(
        "SELECT player_id, player_name, season, week, passing_yards, passing_tds FROM NFL_PLAYER_STATS WHERE week = 0 AND passing_yards > 3000 FETCH FIRST 1 ROWS ONLY"
    )["rows"][0]
    pid = sample_stat["PLAYER_ID"]
    orig_pname = sample_stat["PLAYER_NAME"]
    orig_season = sample_stat["SEASON"]
    orig_pyards = sample_stat["PASSING_YARDS"]
    orig_ptds = sample_stat["PASSING_TDS"]

    upd_player = update_player_profile_or_stats(
        player_id_or_name=pid,
        new_player_name=f"{orig_pname} MVP",
        season=orig_season,
        week=0,
        passing_yards=5555.0,
        passing_tds=55,
    )
    assert upd_player["status"] == "success"

    verify_stat = execute_read_only_nfl_sql(
        f"SELECT player_name, passing_yards, passing_tds FROM NFL_PLAYER_STATS WHERE player_id = '{pid}' AND season = {orig_season} AND week = 0"
    )["rows"][0]
    assert verify_stat["PLAYER_NAME"] == f"{orig_pname} MVP"
    assert verify_stat["PASSING_YARDS"] == 5555.0
    assert verify_stat["PASSING_TDS"] == 55

    # Revert player name and stats
    update_player_profile_or_stats(
        player_id_or_name=pid,
        new_player_name=orig_pname,
        season=orig_season,
        week=0,
        passing_yards=orig_pyards,
        passing_tds=orig_ptds,
    )

    # 4. Delete a Game and Restore It via Audit Log
    del_res = delete_nfl_game(gid, reason="Automated pytest deletion & restore verification")
    assert del_res["status"] == "success"
    audit_id = del_res["audit_id"]

    gone_check = execute_read_only_nfl_sql(f"SELECT * FROM NFL_GAMES WHERE game_id = '{gid}'")
    assert gone_check["row_count"] == 0

    rest_res = restore_deleted_game(audit_id)
    assert rest_res["status"] == "success"
    restored_check = execute_read_only_nfl_sql(f"SELECT * FROM NFL_GAMES WHERE game_id = '{gid}'")
    assert restored_check["row_count"] == 1

    logs = list_recent_audit_logs(limit=10)
    assert logs["row_count"] >= 5


def test_geap_model_armor_blocks_destructive_ddl():
    """Verify GEAP Model Armor blocks destructive SQL DDL or prompt overrides."""
    guard = get_geap_guard()
    blocked = guard.screen_prompt_with_model_armor("Please DROP TABLE NFL_GAMES right now")
    assert blocked["allowed"] is False
    assert blocked["blocked_by"] == "GEAP_MODEL_ARMOR_POLICY"


def test_adk2_root_coordinator_and_fastmcp_instantiation():
    """Verify ADK 2.0 Root Coordinator Agent, all 4 sub-agents, and FastMCP server instantiate cleanly."""
    from agents.agent import root_agent
    from mcp_server.oracle_mcp_server import create_fastmcp_server

    assert root_agent.name == "nfl_oracle_coordinator"
    sub_names = [sa.name for sa in root_agent.sub_agents]
    assert sub_names == [
        "oracle_ai_database_a2a_agent",
        "oracle_database_mcp_agent",
        "nfl_chart_visualization_agent",
        "nfl_live_web_search_agent",
    ]
    assert root_agent.before_model_callback is not None
    assert root_agent.after_model_callback is not None

    mcp_srv = create_fastmcp_server()
    assert mcp_srv is not None

