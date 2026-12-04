-- =============================================================================
-- 04_create_retail_schemas_and_grants.sql
-- Run as ADMIN / SYSDBA on Oracle AI Database 26ai Base Database (BaseDB) or
-- Oracle Autonomous AI Database 26ai BEFORE running 05_create_retail_schema.sql
-- or `python data/load_into_oracle.py --domain retail`.
--
-- Creates two least-privilege separated database accounts per Oracle Maximum
-- Security Architecture (MSA) & Google Cloud Well-Architected Security Pillar:
--   1. INDUSTRY_RETAIL     (Schema Owner: owns all RETAIL_* tables, indexes, and views)
--   2. INDUSTRY_RETAIL_APP (Gemini App User / Data Worker: runtime account for MCP, ADK 2.0, and A2A)
-- =============================================================================

-- 1. Create Schema Owner / Admin: INDUSTRY_RETAIL
DECLARE
    v_count NUMBER;
BEGIN
    SELECT COUNT(*) INTO v_count FROM all_users WHERE username = 'INDUSTRY_RETAIL';
    IF v_count = 0 THEN
        EXECUTE IMMEDIATE 'CREATE USER INDUSTRY_RETAIL IDENTIFIED BY "&INDUSTRY_RETAIL_PASSWORD" DEFAULT TABLESPACE DATA QUOTA UNLIMITED ON DATA';
    ELSE
        EXECUTE IMMEDIATE 'ALTER USER INDUSTRY_RETAIL DEFAULT TABLESPACE DATA QUOTA UNLIMITED ON DATA ACCOUNT UNLOCK';
    END IF;
END;
/

GRANT CREATE SESSION, CONNECT, RESOURCE, DWROLE, CREATE VIEW, CREATE TRIGGER, CREATE SEQUENCE, CREATE PROCEDURE, CREATE SYNONYM TO INDUSTRY_RETAIL;

BEGIN
    EXECUTE IMMEDIATE 'GRANT EXECUTE ON DBMS_CLOUD TO INDUSTRY_RETAIL';
    EXECUTE IMMEDIATE 'GRANT EXECUTE ON DBMS_CLOUD_AI TO INDUSTRY_RETAIL';
    EXECUTE IMMEDIATE 'GRANT EXECUTE ON DBMS_CLOUD_AI_AGENT TO INDUSTRY_RETAIL';
EXCEPTION
    WHEN OTHERS THEN NULL;
END;
/

-- 2. Create Gemini App User / Runtime Data Worker Account: INDUSTRY_RETAIL_APP (Least Privilege, 0M Quota)
DECLARE
    v_count NUMBER;
BEGIN
    SELECT COUNT(*) INTO v_count FROM all_users WHERE username = 'INDUSTRY_RETAIL_APP';
    IF v_count = 0 THEN
        EXECUTE IMMEDIATE 'CREATE USER INDUSTRY_RETAIL_APP IDENTIFIED BY "&INDUSTRY_RETAIL_APP_PASSWORD" DEFAULT TABLESPACE DATA QUOTA 0M ON DATA';
    ELSE
        EXECUTE IMMEDIATE 'ALTER USER INDUSTRY_RETAIL_APP ACCOUNT UNLOCK';
    END IF;
END;
/

GRANT CREATE SESSION, CONNECT, CREATE SYNONYM TO INDUSTRY_RETAIL_APP;

BEGIN
    EXECUTE IMMEDIATE 'GRANT EXECUTE ON DBMS_CLOUD_AI TO INDUSTRY_RETAIL_APP';
EXCEPTION
    WHEN OTHERS THEN NULL;
END;
/

-- 3. Enable ORDS / OAuth 2.0 on INDUSTRY_RETAIL and INDUSTRY_RETAIL_APP for Oracle AI Database Agent (A2A)
BEGIN
    ORDS_ADMIN.ENABLE_SCHEMA(
        p_enabled             => TRUE,
        p_schema              => 'INDUSTRY_RETAIL',
        p_url_mapping_type    => 'BASE_PATH',
        p_url_mapping_pattern => 'industry_retail',
        p_auto_rest_auth      => TRUE
    );
    ORDS_ADMIN.ENABLE_SCHEMA(
        p_enabled             => TRUE,
        p_schema              => 'INDUSTRY_RETAIL_APP',
        p_url_mapping_type    => 'BASE_PATH',
        p_url_mapping_pattern => 'industry_retail_app',
        p_auto_rest_auth      => TRUE
    );
EXCEPTION
    WHEN OTHERS THEN NULL;
END;
/

-- 4. Create AFTER LOGON Trigger on INDUSTRY_RETAIL_APP so unqualified SQL resolves to INDUSTRY_RETAIL
CREATE OR REPLACE TRIGGER INDUSTRY_RETAIL_APP.SET_INDUSTRY_RETAIL_SCHEMA_TRG
AFTER LOGON ON INDUSTRY_RETAIL_APP.SCHEMA
BEGIN
    EXECUTE IMMEDIATE 'ALTER SESSION SET CURRENT_SCHEMA = INDUSTRY_RETAIL';
END;
/
