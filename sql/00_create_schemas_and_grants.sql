-- =============================================================================
-- 00_create_schemas_and_grants.sql
-- Run as ADMIN on Oracle Autonomous AI Database 26ai (or BaseDB/Exadata) BEFORE
-- running 01_create_nfl_schema.sql or `python data/load_into_oracle.py --domain nfl`.
--
-- Creates two least-privilege separated database accounts per Oracle Maximum
-- Security Architecture (MSA) & Google Cloud Well-Architected Security Pillar:
--   1. SPORTS_NFL     (Schema Owner: owns all NFL_* tables, indexes, and views)
--   2. SPORTS_NFL_APP (Data Worker: runtime account for MCP, ADK 2.0, and A2A)
-- =============================================================================

-- 1. Create Schema Owner: SPORTS_NFL
DECLARE
    v_count NUMBER;
BEGIN
    SELECT COUNT(*) INTO v_count FROM all_users WHERE username = 'SPORTS_NFL';
    IF v_count = 0 THEN
        EXECUTE IMMEDIATE 'CREATE USER SPORTS_NFL IDENTIFIED BY "&SPORTS_NFL_PASSWORD" DEFAULT TABLESPACE DATA QUOTA UNLIMITED ON DATA';
    ELSE
        EXECUTE IMMEDIATE 'ALTER USER SPORTS_NFL IDENTIFIED BY "&SPORTS_NFL_PASSWORD" QUOTA UNLIMITED ON DATA ACCOUNT UNLOCK';
    END IF;
END;
/

GRANT CREATE SESSION, CONNECT, RESOURCE, DWROLE, CREATE VIEW, CREATE TRIGGER, CREATE SEQUENCE, CREATE PROCEDURE TO SPORTS_NFL;

BEGIN
    EXECUTE IMMEDIATE 'GRANT EXECUTE ON DBMS_CLOUD TO SPORTS_NFL';
    EXECUTE IMMEDIATE 'GRANT EXECUTE ON DBMS_CLOUD_AI TO SPORTS_NFL';
EXCEPTION
    WHEN OTHERS THEN NULL;
END;
/

-- 2. Create Runtime Data Worker Account: SPORTS_NFL_APP (Least Privilege, 0M Quota)
DECLARE
    v_count NUMBER;
BEGIN
    SELECT COUNT(*) INTO v_count FROM all_users WHERE username = 'SPORTS_NFL_APP';
    IF v_count = 0 THEN
        EXECUTE IMMEDIATE 'CREATE USER SPORTS_NFL_APP IDENTIFIED BY "&SPORTS_NFL_APP_PASSWORD" DEFAULT TABLESPACE DATA QUOTA 0M ON DATA';
    ELSE
        EXECUTE IMMEDIATE 'ALTER USER SPORTS_NFL_APP IDENTIFIED BY "&SPORTS_NFL_APP_PASSWORD" ACCOUNT UNLOCK';
    END IF;
END;
/

GRANT CREATE SESSION, CONNECT, CREATE SYNONYM TO SPORTS_NFL_APP;

BEGIN
    EXECUTE IMMEDIATE 'GRANT EXECUTE ON DBMS_CLOUD_AI TO SPORTS_NFL_APP';
EXCEPTION
    WHEN OTHERS THEN NULL;
END;
/

-- 3. Enable ORDS / OAuth 2.0 on SPORTS_NFL and SPORTS_NFL_APP for Oracle AI Database Agent (A2A)
BEGIN
    ORDS_ADMIN.ENABLE_SCHEMA(
        p_enabled             => TRUE,
        p_schema              => 'SPORTS_NFL',
        p_url_mapping_type    => 'BASE_PATH',
        p_url_mapping_pattern => 'sports_nfl',
        p_auto_rest_auth      => TRUE
    );
    ORDS_ADMIN.ENABLE_SCHEMA(
        p_enabled             => TRUE,
        p_schema              => 'SPORTS_NFL_APP',
        p_url_mapping_type    => 'BASE_PATH',
        p_url_mapping_pattern => 'sports_nfl_app',
        p_auto_rest_auth      => TRUE
    );
EXCEPTION
    WHEN OTHERS THEN NULL;
END;
/

-- 4. Create AFTER LOGON Trigger on SPORTS_NFL_APP so unqualified SQL resolves to SPORTS_NFL
CREATE OR REPLACE TRIGGER SPORTS_NFL_APP.SET_SPORTS_NFL_SCHEMA_TRG
AFTER LOGON ON SPORTS_NFL_APP.SCHEMA
BEGIN
    EXECUTE IMMEDIATE 'ALTER SESSION SET CURRENT_SCHEMA = SPORTS_NFL';
END;
/
