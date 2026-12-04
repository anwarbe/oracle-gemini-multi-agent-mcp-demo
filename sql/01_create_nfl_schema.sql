-- ============================================================================
-- 01_create_nfl_schema.sql
-- Oracle Database Relational Schema for 20-Year NFL Conversational Analytics
-- Compatible with:
--   - Oracle Autonomous AI Database (19c, 23ai, 26ai)
--   - Oracle Exadata Database@Google Cloud
--   - Oracle BaseDB on Oracle Database@Google Cloud
--   - Self-Managed Oracle Database on GCE
-- ============================================================================

-- Note: Run as the schema owner (`SPORTS_NFL`) or ADMIN inside the target schema.
-- Every table and column includes descriptive COMMENT metadata to maximize
-- Oracle Select AI (DBMS_CLOUD_AI) and NL2SQL accuracy.

-- 1. NFL_STADIUMS (Venue Reference Entity)
BEGIN
    EXECUTE IMMEDIATE 'DROP TABLE NFL_STADIUMS CASCADE CONSTRAINTS';
EXCEPTION
    WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF;
END;
/

CREATE TABLE NFL_STADIUMS (
    stadium_id          VARCHAR2(50)    PRIMARY KEY,
    stadium_name        VARCHAR2(120)   NOT NULL,
    city                VARCHAR2(80),
    state_or_country    VARCHAR2(50),
    roof_type           VARCHAR2(30),
    surface_type        VARCHAR2(40),
    capacity            NUMBER(10),
    opened_year         NUMBER(4)
);

COMMENT ON TABLE NFL_STADIUMS IS 'NFL stadiums and international venues hosting regular season and playoff games.';
COMMENT ON COLUMN NFL_STADIUMS.stadium_id IS 'Official NFL GSIS stadium code (e.g., KAN00, SFO01).';
COMMENT ON COLUMN NFL_STADIUMS.roof_type IS 'Stadium roof configuration: outdoors, dome, closed, or open.';
COMMENT ON COLUMN NFL_STADIUMS.surface_type IS 'Playing surface material: grass, fieldturf, a_turf, matrixturf.';

-- 2. NFL_TEAMS (32 Active NFL Franchises)
BEGIN
    EXECUTE IMMEDIATE 'DROP TABLE NFL_TEAMS CASCADE CONSTRAINTS';
EXCEPTION
    WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF;
END;
/

CREATE TABLE NFL_TEAMS (
    team_abbr           VARCHAR2(10)    PRIMARY KEY,
    team_name           VARCHAR2(100)   NOT NULL,
    city                VARCHAR2(60)    NOT NULL,
    nickname            VARCHAR2(60)    NOT NULL,
    conference          VARCHAR2(10)    NOT NULL,
    division            VARCHAR2(20)    NOT NULL,
    primary_color       VARCHAR2(20),
    secondary_color     VARCHAR2(20),
    head_coach          VARCHAR2(100),
    home_stadium_id     VARCHAR2(50),
    founded_year        NUMBER(4),
    super_bowl_titles   NUMBER(4)       DEFAULT 0,
    updated_at          TIMESTAMP       DEFAULT CURRENT_TIMESTAMP
);

COMMENT ON TABLE NFL_TEAMS IS 'Master table of the 32 NFL franchises with conference, division, brand colors, and current head coach.';
COMMENT ON COLUMN NFL_TEAMS.team_abbr IS 'Standard 2- or 3-letter NFL team abbreviation (e.g., KC, SF, PHI, DAL, BUF).';
COMMENT ON COLUMN NFL_TEAMS.team_name IS 'Full official franchise display name (e.g., Kansas City Chiefs). Editable via DML tool.';

-- 3. NFL_GAMES (>= 5,300 Real NFL Games from 2006 to 2025)
BEGIN
    EXECUTE IMMEDIATE 'DROP TABLE NFL_GAMES CASCADE CONSTRAINTS';
EXCEPTION
    WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF;
END;
/

CREATE TABLE NFL_GAMES (
    game_id             VARCHAR2(30)    PRIMARY KEY,
    season              NUMBER(4)       NOT NULL,
    game_type           VARCHAR2(10)    NOT NULL,
    week                NUMBER(3)       NOT NULL,
    game_date           VARCHAR2(20)    NOT NULL,
    weekday             VARCHAR2(20),
    kickoff_time_et     VARCHAR2(20),
    home_team           VARCHAR2(10)    NOT NULL,
    home_team_name      VARCHAR2(100)   NOT NULL,
    away_team           VARCHAR2(10)    NOT NULL,
    away_team_name      VARCHAR2(100)   NOT NULL,
    home_score          NUMBER(5),
    away_score          NUMBER(5),
    total_points        NUMBER(5),
    point_differential  NUMBER(5),
    winner_team         VARCHAR2(10),
    overtime_flag       NUMBER(1)       DEFAULT 0,
    attendance          NUMBER(10),
    stadium_id          VARCHAR2(50),
    stadium_name        VARCHAR2(120),
    roof_type           VARCHAR2(30),
    surface_type        VARCHAR2(40),
    temp_fahrenheit     NUMBER(5,1),
    wind_mph            NUMBER(5,1),
    referee_name        VARCHAR2(100),
    spread_line         NUMBER(6,2),
    total_line          NUMBER(6,2),
    updated_at          TIMESTAMP       DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_nfl_games_season_week ON NFL_GAMES(season, week);
CREATE INDEX idx_nfl_games_home_team ON NFL_GAMES(home_team);
CREATE INDEX idx_nfl_games_away_team ON NFL_GAMES(away_team);

COMMENT ON TABLE NFL_GAMES IS 'Historical and scheduled NFL games spanning 20 seasons (2006-2025) including scores, attendance, stadium, weather, and officials.';
COMMENT ON COLUMN NFL_GAMES.game_id IS 'Official NFL GSIS game identifier formatted as YYYY_WW_AWAY_HOME (e.g., 2024_01_BAL_KC).';
COMMENT ON COLUMN NFL_GAMES.season IS 'NFL season year (2006 through 2025). Note: Super Bowl for season N is played in February of year N+1.';
COMMENT ON COLUMN NFL_GAMES.game_type IS 'Game stage: REG (Regular Season), WC (Wild Card), DIV (Divisional), CON (Conference Championship), SB (Super Bowl).';
COMMENT ON COLUMN NFL_GAMES.winner_team IS 'Winning team abbreviation (joins to NFL_TEAMS.team_abbr) or TIE.';
COMMENT ON COLUMN NFL_GAMES.attendance IS 'Official stadium attendance count for the game. Editable via DML tool.';

-- 4. NFL_TEAM_PERFORMANCE (>= 10,600 Real Team-Game Split Records 2006-2025)
BEGIN
    EXECUTE IMMEDIATE 'DROP TABLE NFL_TEAM_PERFORMANCE CASCADE CONSTRAINTS';
EXCEPTION
    WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF;
END;
/

CREATE TABLE NFL_TEAM_PERFORMANCE (
    perf_id             NUMBER          PRIMARY KEY,
    game_id             VARCHAR2(30)    NOT NULL,
    season              NUMBER(4)       NOT NULL,
    game_type           VARCHAR2(10)    NOT NULL,
    week                NUMBER(3)       NOT NULL,
    game_date           VARCHAR2(20),
    team_abbr           VARCHAR2(10)    NOT NULL,
    team_name           VARCHAR2(100)   NOT NULL,
    conference          VARCHAR2(10),
    division            VARCHAR2(20),
    opponent_abbr       VARCHAR2(10)    NOT NULL,
    opponent_name       VARCHAR2(100),
    home_away           VARCHAR2(10)    NOT NULL,
    points_scored       NUMBER(5),
    points_allowed      NUMBER(5),
    point_margin        NUMBER(5),
    result              VARCHAR2(5),
    head_coach          VARCHAR2(100),
    rest_days           NUMBER(4),
    moneyline           NUMBER(8),
    spread_line         NUMBER(6,2),
    attendance          NUMBER(10)
);

CREATE INDEX idx_nfl_team_perf_team_season ON NFL_TEAM_PERFORMANCE(team_abbr, season);
CREATE INDEX idx_nfl_team_perf_game ON NFL_TEAM_PERFORMANCE(game_id);

COMMENT ON TABLE NFL_TEAM_PERFORMANCE IS 'Team-level game performance records (>10,600 rows across 2006-2025), storing each team game outcome, points scored/allowed, rest days, and coaching.';
COMMENT ON COLUMN NFL_TEAM_PERFORMANCE.game_type IS 'Game stage code: REG = Regular Season, WC = Wild Card, DIV = Divisional, CON = Conference Championship, SB = Super Bowl.';
COMMENT ON COLUMN NFL_TEAM_PERFORMANCE.result IS 'W if the team won the game, L if lost, T if tied. For Super Bowl winners, filter game_type = ''SB'' AND result = ''W''.';

-- 5. NFL_PLAYERS (>= 18,000 Real NFL Players from Official GSIS Roster Directory)
BEGIN
    EXECUTE IMMEDIATE 'DROP TABLE NFL_PLAYERS CASCADE CONSTRAINTS';
EXCEPTION
    WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF;
END;
/

CREATE TABLE NFL_PLAYERS (
    player_id           VARCHAR2(30)    PRIMARY KEY,
    player_name         VARCHAR2(120)   NOT NULL,
    first_name          VARCHAR2(60),
    last_name           VARCHAR2(60),
    position            VARCHAR2(15),
    position_group      VARCHAR2(15),
    latest_team         VARCHAR2(10),
    jersey_number       NUMBER(4),
    status              VARCHAR2(20),
    height_inches       NUMBER(5,1),
    weight_lbs          NUMBER(5,1),
    birth_date          VARCHAR2(20),
    college_name        VARCHAR2(120),
    rookie_year         NUMBER(4),
    draft_year          NUMBER(4),
    draft_round         NUMBER(3),
    draft_pick          NUMBER(4),
    years_of_experience NUMBER(3),
    headshot_url        VARCHAR2(400),
    updated_at          TIMESTAMP       DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_nfl_players_name ON NFL_PLAYERS(player_name);
CREATE INDEX idx_nfl_players_team_pos ON NFL_PLAYERS(latest_team, position);

COMMENT ON TABLE NFL_PLAYERS IS 'Comprehensive directory of NFL players (>18,000 players) with position, team, physical attributes, college, and draft provenance.';

-- 6. NFL_PLAYER_STATS (>= 50,000 Real Weekly & Seasonal Player Stat Lines)
BEGIN
    EXECUTE IMMEDIATE 'DROP TABLE NFL_PLAYER_STATS CASCADE CONSTRAINTS';
EXCEPTION
    WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF;
END;
/

CREATE TABLE NFL_PLAYER_STATS (
    stat_id             NUMBER          PRIMARY KEY,
    player_id           VARCHAR2(30)    NOT NULL,
    player_name         VARCHAR2(120)   NOT NULL,
    position            VARCHAR2(15),
    team_abbr           VARCHAR2(10)    NOT NULL,
    season              NUMBER(4)       NOT NULL,
    week                NUMBER(3)       NOT NULL,
    season_type         VARCHAR2(10)    NOT NULL,
    opponent_team       VARCHAR2(10),
    completions         NUMBER(6)       DEFAULT 0,
    attempts            NUMBER(6)       DEFAULT 0,
    passing_yards       NUMBER(8,1)     DEFAULT 0,
    passing_tds         NUMBER(5)       DEFAULT 0,
    interceptions       NUMBER(5)       DEFAULT 0,
    sacks_taken         NUMBER(5)       DEFAULT 0,
    passing_epa         NUMBER(10,3)    DEFAULT 0,
    carries             NUMBER(6)       DEFAULT 0,
    rushing_yards       NUMBER(8,1)     DEFAULT 0,
    rushing_tds         NUMBER(5)       DEFAULT 0,
    rushing_epa         NUMBER(10,3)    DEFAULT 0,
    receptions          NUMBER(6)       DEFAULT 0,
    targets             NUMBER(6)       DEFAULT 0,
    receiving_yards     NUMBER(8,1)     DEFAULT 0,
    receiving_tds       NUMBER(5)       DEFAULT 0,
    receiving_epa       NUMBER(10,3)    DEFAULT 0,
    fantasy_points_ppr  NUMBER(10,2)    DEFAULT 0,
    updated_at          TIMESTAMP       DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_nfl_pstats_player_season ON NFL_PLAYER_STATS(player_id, season);
CREATE INDEX idx_nfl_pstats_name_season ON NFL_PLAYER_STATS(player_name, season);
CREATE INDEX idx_nfl_pstats_team_season ON NFL_PLAYER_STATS(team_abbr, season);

COMMENT ON TABLE NFL_PLAYER_STATS IS 'Granular weekly and seasonal NFL player statistics (>50,000 real stat lines across 2006-2025) including passing, rushing, receiving, EPA, and PPR fantasy points.';

-- 7. NFL_COACHES (>= 10,600 Real Game Coaching Records 2006-2025)
BEGIN
    EXECUTE IMMEDIATE 'DROP TABLE NFL_COACHES CASCADE CONSTRAINTS';
EXCEPTION
    WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF;
END;
/

CREATE TABLE NFL_COACHES (
    coach_record_id     NUMBER          PRIMARY KEY,
    coach_name          VARCHAR2(100)   NOT NULL,
    coach_role          VARCHAR2(40)    DEFAULT 'Head Coach',
    team_abbr           VARCHAR2(10)    NOT NULL,
    team_name           VARCHAR2(100),
    season              NUMBER(4)       NOT NULL,
    week                NUMBER(3)       NOT NULL,
    game_type           VARCHAR2(10)    NOT NULL,
    game_id             VARCHAR2(30)    NOT NULL,
    game_date           VARCHAR2(20),
    opponent_abbr       VARCHAR2(10)    NOT NULL,
    opponent_coach      VARCHAR2(100),
    home_away           VARCHAR2(10)    NOT NULL,
    team_score          NUMBER(5),
    opponent_score      NUMBER(5),
    point_margin        NUMBER(5),
    game_outcome        VARCHAR2(5)
);

CREATE INDEX idx_nfl_coaches_name_season ON NFL_COACHES(coach_name, season);
CREATE INDEX idx_nfl_coaches_team_season ON NFL_COACHES(team_abbr, season);

COMMENT ON TABLE NFL_COACHES IS 'NFL Head Coach game-by-game records (>10,600 records from 2006-2025) tracking coaching matchups, scores, margins, and win/loss outcomes.';

-- 8. NFL_DRAFT_PICKS (>= 5,100 Real NFL Draft Selections 2006-2025)
BEGIN
    EXECUTE IMMEDIATE 'DROP TABLE NFL_DRAFT_PICKS CASCADE CONSTRAINTS';
EXCEPTION
    WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF;
END;
/

CREATE TABLE NFL_DRAFT_PICKS (
    draft_id            NUMBER          PRIMARY KEY,
    season              NUMBER(4)       NOT NULL,
    round               NUMBER(3)       NOT NULL,
    pick                NUMBER(4)       NOT NULL,
    team_abbr           VARCHAR2(10)    NOT NULL,
    gsis_id             VARCHAR2(30),
    player_name         VARCHAR2(120)   NOT NULL,
    position            VARCHAR2(15),
    category            VARCHAR2(20),
    college             VARCHAR2(120),
    age_at_draft        NUMBER(4),
    career_games        NUMBER(5)       DEFAULT 0,
    pro_bowls           NUMBER(3)       DEFAULT 0,
    all_pro_first_team  NUMBER(3)       DEFAULT 0,
    weighted_career_av  NUMBER(6)       DEFAULT 0
);

CREATE INDEX idx_nfl_draft_season_round ON NFL_DRAFT_PICKS(season, round);
CREATE INDEX idx_nfl_draft_team ON NFL_DRAFT_PICKS(team_abbr);

COMMENT ON TABLE NFL_DRAFT_PICKS IS 'Historical NFL Draft selections (2006-2025, >5,100 picks) with round, overall pick, drafting team, college, Pro Bowls, All-Pro honors, and Career Approximate Value.';

-- 9. NFL_AUDIT_LOG (Governance & Reversible DML Mutation Log)
BEGIN
    EXECUTE IMMEDIATE 'DROP TABLE NFL_AUDIT_LOG CASCADE CONSTRAINTS';
EXCEPTION
    WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF;
END;
/

CREATE TABLE NFL_AUDIT_LOG (
    audit_id            NUMBER          PRIMARY KEY,
    operation_type      VARCHAR2(30)    NOT NULL,
    target_table        VARCHAR2(50)    NOT NULL,
    target_pk           VARCHAR2(100)   NOT NULL,
    actor_identity      VARCHAR2(120)   DEFAULT 'gemini_enterprise_user',
    summary_description VARCHAR2(500),
    before_json         CLOB,
    after_json          CLOB,
    created_at          TIMESTAMP       DEFAULT CURRENT_TIMESTAMP
);

COMMENT ON TABLE NFL_AUDIT_LOG IS 'Audit log tracking all DML mutations (team name updates, game/score/attendance updates, player stat edits, and game deletions) with before/after JSON snapshots for one-click rollback.';

-- 10. Analytical Views for Instant Aggregations
CREATE OR REPLACE VIEW NFL_COACH_CAREER_SUMMARY_V AS
SELECT
    coach_name,
    COUNT(*) AS total_games_coached,
    MIN(season) AS first_season_in_window,
    MAX(season) AS latest_season_in_window,
    SUM(CASE WHEN game_outcome = 'W' THEN 1 ELSE 0 END) AS wins,
    SUM(CASE WHEN game_outcome = 'L' THEN 1 ELSE 0 END) AS losses,
    SUM(CASE WHEN game_outcome = 'T' THEN 1 ELSE 0 END) AS ties,
    ROUND(
        SUM(CASE WHEN game_outcome = 'W' THEN 1 ELSE 0 END) * 100.0 / NULLIF(COUNT(*), 0),
        2
    ) AS win_pct,
    SUM(CASE WHEN game_type = 'SB' AND game_outcome = 'W' THEN 1 ELSE 0 END) AS super_bowl_wins,
    ROUND(AVG(team_score), 2) AS avg_points_scored,
    ROUND(AVG(opponent_score), 2) AS avg_points_allowed
FROM NFL_COACHES
GROUP BY coach_name;

CREATE OR REPLACE VIEW NFL_TEAM_SEASON_STANDINGS_V AS
SELECT
    season,
    team_abbr,
    MAX(team_name) AS team_name,
    MAX(conference) AS conference,
    MAX(division) AS division,
    COUNT(*) AS games_played,
    SUM(CASE WHEN result = 'W' THEN 1 ELSE 0 END) AS wins,
    SUM(CASE WHEN result = 'L' THEN 1 ELSE 0 END) AS losses,
    SUM(CASE WHEN result = 'T' THEN 1 ELSE 0 END) AS ties,
    SUM(points_scored) AS total_points_for,
    SUM(points_allowed) AS total_points_against,
    SUM(point_margin) AS net_point_differential,
    ROUND(AVG(attendance), 0) AS avg_game_attendance
FROM NFL_TEAM_PERFORMANCE
WHERE game_type = 'REG'
GROUP BY season, team_abbr;

-- 11. Least-Privilege Grants from Schema Owner (SPORTS_NFL) to Data Worker (SPORTS_NFL_APP)
BEGIN
    EXECUTE IMMEDIATE 'GRANT SELECT, INSERT, UPDATE, DELETE ON NFL_STADIUMS TO SPORTS_NFL_APP';
    EXECUTE IMMEDIATE 'GRANT SELECT, INSERT, UPDATE, DELETE ON NFL_TEAMS TO SPORTS_NFL_APP';
    EXECUTE IMMEDIATE 'GRANT SELECT, INSERT, UPDATE, DELETE ON NFL_GAMES TO SPORTS_NFL_APP';
    EXECUTE IMMEDIATE 'GRANT SELECT, INSERT, UPDATE, DELETE ON NFL_TEAM_PERFORMANCE TO SPORTS_NFL_APP';
    EXECUTE IMMEDIATE 'GRANT SELECT, INSERT, UPDATE, DELETE ON NFL_PLAYERS TO SPORTS_NFL_APP';
    EXECUTE IMMEDIATE 'GRANT SELECT, INSERT, UPDATE, DELETE ON NFL_PLAYER_STATS TO SPORTS_NFL_APP';
    EXECUTE IMMEDIATE 'GRANT SELECT, INSERT, UPDATE, DELETE ON NFL_COACHES TO SPORTS_NFL_APP';
    EXECUTE IMMEDIATE 'GRANT SELECT, INSERT, UPDATE, DELETE ON NFL_DRAFT_PICKS TO SPORTS_NFL_APP';
    EXECUTE IMMEDIATE 'GRANT SELECT, INSERT, UPDATE, DELETE ON NFL_AUDIT_LOG TO SPORTS_NFL_APP';
    EXECUTE IMMEDIATE 'GRANT SELECT ON NFL_COACH_CAREER_SUMMARY_V TO SPORTS_NFL_APP';
    EXECUTE IMMEDIATE 'GRANT SELECT ON NFL_TEAM_SEASON_STANDINGS_V TO SPORTS_NFL_APP';
EXCEPTION
    WHEN OTHERS THEN NULL;
END;
/
