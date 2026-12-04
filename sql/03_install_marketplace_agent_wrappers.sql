-- ============================================================================
-- 03_install_marketplace_agent_wrappers.sql
-- Exact wrapper script for installing the Marketplace Oracle AI Database Agent
-- into the target Oracle Autonomous AI Database schema per Oracle's official
-- "Oracle AI Database Agent via Google Private Offer v1.1" documentation:
--   https://github.com/oracle-devrel/oracle-autonomous-database-samples.git
--   Directory: google-gemini-marketplace-agents/oracle_ai_database_agent
-- ============================================================================

-- Step 1: Ensure ORDS is enabled on the target schema so the A2A server at
-- https://dataaccess.adb.us-ashburn-1.oraclecloudapps.com/adb/a2a/v1/agents/oracle_ai_database_agent
-- can authenticate the user via OAuth 2.0 and invoke DBMS_CLOUD_AI_AGENT.
BEGIN
    ORDS.ENABLE_SCHEMA(
        p_enabled             => TRUE,
        p_schema              => USER,
        p_url_mapping_type    => 'BASE_PATH',
        p_url_mapping_pattern => LOWER(USER),
        p_auto_rest_auth      => TRUE
    );
    COMMIT;
END;
/

-- Step 2: Execute Oracle's immutable installation scripts from a clone of:
--   git clone https://github.com/oracle-devrel/oracle-autonomous-database-samples.git
--   cd oracle-autonomous-database-samples/google-gemini-marketplace-agents/oracle_ai_database_agent
--
-- Uncomment the two lines below when running inside SQL*Plus / SQLcl from that directory:
-- @oracle_ai_database_agent_tool.sql
-- @oracle_ai_database_agent.sql
--
-- When prompted by `@oracle_ai_database_agent_tool.sql` and `@oracle_ai_database_agent.sql`:
--   Enter value for schema_name:     INDUSTRY_RETAIL | INDUSTRY_BANKING | INDUSTRY_HEALTHCARE | SPORTS_NFL
--   Enter value for ai_profile_name: INDUSTRY_RETAIL_AGENT | INDUSTRY_BANKING_AGENT | INDUSTRY_HEALTHCARE_AGENT | SPORTS_NFL_AGENT
