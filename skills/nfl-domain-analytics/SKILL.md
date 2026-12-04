---
name: nfl-domain-analytics
description: >
  Domain expertise and SQL query patterns for 20-year National Football League (NFL)
  relational analytics (2006–2025) across players, coaches, positions, teams, games,
  attendance, and draft picks in Oracle Database. Use whenever answering questions about
  NFL statistics, comparing players or coaches, or validating football metrics.
---

# NFL Domain Analytics Skill (`SPORTS_NFL` Schema, 2006–2025)

## 1. Security Model, Topology & MCP Backends
- **Topology**: Oracle Autonomous AI Database 26ai (`ADB`) on Oracle Database@Google Cloud.
- **Default MCP Backend**: `gcp_managed_oracle_mcp` (Google Cloud Managed Oracle DB MCP at `https://oracledatabase.googleapis.com/mcp`).
- **Admin / Schema Owner**: `SPORTS_NFL`
- **Gemini App Runtime User**: `SPORTS_NFL_APP` (`0M` tablespace quota, `AFTER LOGON` trigger `SET_SPORTS_NFL_SCHEMA_TRG` sets `CURRENT_SCHEMA = SPORTS_NFL`)
- **Select AI Profile**: `SPORTS_NFL_AGENT` (`sql/02_create_select_ai_profile.sql`)

## 2. Entity & Table Semantics (`SPORTS_NFL` Schema)

| Table / View | Primary Key | Row Count (2006–2025) | Purpose & Query Guidance |
| :--- | :--- | :--- | :--- |
| **`NFL_TEAMS`** | `team_abbr` | 32 active franchises | Master franchise attributes: `team_name`, `city`, `nickname`, `conference` (`AFC`/`NFC`), `division`, `primary_color`, `secondary_color`, `head_coach`, `super_bowl_titles`. |
| **`NFL_TEAM_PERFORMANCE`** | `perf_id` | 10,862 rows | Team-level game split rows (`HOME` and `AWAY` per game): `points_scored`, `points_allowed`, `point_margin`, `result` (`W`/`L`/`T`), `head_coach`, `rest_days`, `moneyline`, `spread_line`, `attendance`. |
| **`NFL_GAMES`** | `game_id` | 5,431 rows | Official NFL GSIS games (`YYYY_WW_AWAY_HOME`, e.g., `2024_01_BAL_KC`): `season`, `game_type` (`REG`, `WC`, `DIV`, `CON`, `SB`), `week`, `game_date`, `kickoff_time_et`, `home_team`, `away_team`, `home_score`, `away_score`, `total_points`, `attendance`, `stadium_name`, `roof_type`, `surface_type`, `temp_fahrenheit`, `wind_mph`, `referee_name`. |
| **`NFL_PLAYERS`** | `player_id` | 24,854 rows | Official GSIS player directory: `player_name`, `position`, `position_group`, `latest_team`, `jersey_number`, `height_inches`, `weight_lbs`, `college_name`, `rookie_year`, `draft_year`, `draft_round`, `draft_pick`. |
| **`NFL_PLAYER_STATS`** | `stat_id` | 63,157 rows | Weekly (`week >= 1`) and **Full-Season Summary (`week = 0`)** player statistics: `completions`, `attempts`, `passing_yards`, `passing_tds`, `interceptions`, `passing_epa`, `carries`, `rushing_yards`, `rushing_tds`, `rushing_epa`, `receptions`, `targets`, `receiving_yards`, `receiving_tds`, `receiving_epa`, `fantasy_points_ppr`. |
| **`NFL_COACHES`** | `coach_record_id` | 10,862 rows | Game-by-game head coaching records (`coach_name`, `team_abbr`, `season`, `week`, `game_type`, `opponent_coach`, `team_score`, `opponent_score`, `game_outcome`). Use `NFL_COACH_CAREER_SUMMARY_V` for career totals. |
| **`NFL_DRAFT_PICKS`** | `draft_id` | 5,111 rows | NFL Draft selections (`2006–2025`): `season`, `round`, `pick`, `team_abbr`, `player_name`, `position`, `college`, `pro_bowls`, `all_pro_first_team`, `weighted_career_av`. |

## 3. Critical Query Rules
1. **Season Totals vs. Weekly Game Logs in `NFL_PLAYER_STATS`**:
   - Always filter `WHERE week = 0 AND season_type = 'REG'` when aggregating multi-year or single-season totals across `2006–2025` so weekly rows and full-season summary rows are never double-counted.
   - Filter `WHERE week >= 1` when inspecting individual game-by-game logs.
2. **Franchise Relocations Normalized**:
   - Historical team codes (`OAK`, `SD`, `STL`, `WSH`, `JAC`, `LAR`) are normalized to their canonical modern 32-team codes (`LV`, `LAC`, `LA`, `WAS`, `JAX`, `LA`) so 20-year franchise queries remain continuous.
3. **Game Stages (`game_type`)**:
   - `REG` = Regular Season
   - `WC` = Wild Card Round
   - `DIV` = Divisional Round
   - `CON` = Conference Championship
   - `SB` = Super Bowl
