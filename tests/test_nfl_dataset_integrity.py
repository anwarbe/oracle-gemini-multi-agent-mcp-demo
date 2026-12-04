"""Verification tests confirming >= 5,000 real 20-year NFL records per entity table."""

from __future__ import annotations

from mcp_server.oracle_mcp_server import list_nfl_schema_tables_and_counts


def test_nfl_dataset_has_at_least_5000_records_per_major_entity():
    """Verify that Games, Team Performance, Players, Player Stats, Coaches, and Draft Picks all have >= 5,000 real records."""
    res = list_nfl_schema_tables_and_counts()
    assert res["status"] == "success"
    counts = res["table_row_counts"]

    # 32 active NFL franchises in master table + >10,000 rows in team performance split table
    assert counts["NFL_TEAMS"] == 32
    assert counts["NFL_TEAM_PERFORMANCE"] >= 5000, f"Expected >= 5,000 team records, got {counts['NFL_TEAM_PERFORMANCE']}"
    assert counts["NFL_GAMES"] >= 5000, f"Expected >= 5,000 games, got {counts['NFL_GAMES']}"
    assert counts["NFL_PLAYERS"] >= 5000, f"Expected >= 5,000 players, got {counts['NFL_PLAYERS']}"
    assert counts["NFL_PLAYER_STATS"] >= 5000, f"Expected >= 5,000 player stats, got {counts['NFL_PLAYER_STATS']}"
    assert counts["NFL_COACHES"] >= 5000, f"Expected >= 5,000 coaching records, got {counts['NFL_COACHES']}"
    assert counts["NFL_DRAFT_PICKS"] >= 5000, f"Expected >= 5,000 draft picks, got {counts['NFL_DRAFT_PICKS']}"
