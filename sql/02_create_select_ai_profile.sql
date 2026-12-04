-- ============================================================================
-- 02_create_select_ai_profile.sql
-- Configures Oracle Autonomous AI Database Select AI (DBMS_CLOUD_AI) Profile
-- (`SPORTS_NFL_AGENT`) targeting schema `SPORTS_NFL`
-- so the Marketplace Oracle AI Database Agent and SPORTS_NFL_APP can query all
-- NFL_* tables via natural language without hitting MAX_TOKENS or A2A timeouts.
-- ============================================================================

BEGIN
    DBMS_CLOUD_AI.SET_ATTRIBUTE(
        profile_name    => 'SPORTS_NFL_AGENT',
        attribute_name  => 'model',
        attribute_value => 'gemini-2.5-flash'
    );
    DBMS_CLOUD_AI.SET_ATTRIBUTE(
        profile_name    => 'SPORTS_NFL_AGENT',
        attribute_name  => 'max_tokens',
        attribute_value => '8192'
    );
    DBMS_CLOUD_AI.SET_ATTRIBUTE(
        profile_name    => 'SPORTS_NFL_AGENT',
        attribute_name  => 'max_reasoning_tokens',
        attribute_value => '0'
    );
    DBMS_CLOUD_AI.SET_ATTRIBUTE(
        profile_name    => 'SPORTS_NFL_AGENT',
        attribute_name  => 'temperature',
        attribute_value => '0'
    );
    DBMS_CLOUD_AI.SET_ATTRIBUTE(
        profile_name    => 'SPORTS_NFL_AGENT',
        attribute_name  => 'comments',
        attribute_value => 'true'
    );
    DBMS_CLOUD_AI.SET_ATTRIBUTE(
        profile_name    => 'SPORTS_NFL_AGENT',
        attribute_name  => 'object_list',
        attribute_value => JSON_ARRAY(
            JSON_OBJECT('owner' VALUE 'SPORTS_NFL', 'name' VALUE 'NFL_TEAMS'),
            JSON_OBJECT('owner' VALUE 'SPORTS_NFL', 'name' VALUE 'NFL_TEAM_PERFORMANCE'),
            JSON_OBJECT('owner' VALUE 'SPORTS_NFL', 'name' VALUE 'NFL_GAMES'),
            JSON_OBJECT('owner' VALUE 'SPORTS_NFL', 'name' VALUE 'NFL_PLAYERS'),
            JSON_OBJECT('owner' VALUE 'SPORTS_NFL', 'name' VALUE 'NFL_PLAYER_STATS'),
            JSON_OBJECT('owner' VALUE 'SPORTS_NFL', 'name' VALUE 'NFL_COACHES'),
            JSON_OBJECT('owner' VALUE 'SPORTS_NFL', 'name' VALUE 'NFL_DRAFT_PICKS'),
            JSON_OBJECT('owner' VALUE 'SPORTS_NFL', 'name' VALUE 'NFL_STADIUMS'),
            JSON_OBJECT('owner' VALUE 'SPORTS_NFL', 'name' VALUE 'NFL_COACH_CAREER_SUMMARY_V'),
            JSON_OBJECT('owner' VALUE 'SPORTS_NFL', 'name' VALUE 'NFL_TEAM_SEASON_STANDINGS_V')
        )
    );
    DBMS_CLOUD_AI.SET_ATTRIBUTE(
        profile_name    => 'SPORTS_NFL_AGENT',
        attribute_name  => 'additional_instructions',
        attribute_value => 'Schema SPORTS_NFL contains NFL data for seasons 2006 through 2025. In NFL_GAMES and NFL_TEAM_PERFORMANCE, GAME_TYPE values are ''SB'' for Super Bowl, ''CON'' for Conference Championship, ''DIV'' for Divisional Playoff, ''WC'' for Wild Card, and ''REG'' for Regular Season. NFL_GAMES.WINNER_TEAM contains the winning team abbreviation which joins to NFL_TEAMS.TEAM_ABBR to get NFL_TEAMS.TEAM_NAME.'
    );
END;
/
