-- =============================================================================
-- 07_create_banking_schemas_and_grants.sql
-- Run as ADMIN on Oracle Autonomous AI Database 26ai BEFORE running
-- 08_create_banking_schema.sql or `python data/load_into_oracle.py --domain banking`.
--
-- Creates two least-privilege separated database accounts per Oracle Maximum
-- Security Architecture (MSA) & Google Cloud Well-Architected Security Pillar:
--   1. INDUSTRY_BANKING     (Schema Owner / Admin: owns all BANKING_* tables, indexes, and views)
--   2. INDUSTRY_BANKING_APP (Gemini App User / Data Worker: runtime account for MCP, ADK 2.0, and A2A)
-- =============================================================================

-- 1. Create Schema Owner / Admin: INDUSTRY_BANKING
DECLARE
    v_count NUMBER;
BEGIN
    SELECT COUNT(*) INTO v_count FROM all_users WHERE username = 'INDUSTRY_BANKING';
    IF v_count = 0 THEN
        EXECUTE IMMEDIATE 'CREATE USER INDUSTRY_BANKING IDENTIFIED BY "&INDUSTRY_BANKING_PASSWORD" DEFAULT TABLESPACE DATA QUOTA UNLIMITED ON DATA';
    ELSE
        EXECUTE IMMEDIATE 'ALTER USER INDUSTRY_BANKING DEFAULT TABLESPACE DATA QUOTA UNLIMITED ON DATA ACCOUNT UNLOCK';
    END IF;
END;
/

GRANT CREATE SESSION, CONNECT, RESOURCE, DWROLE, CREATE VIEW, CREATE TRIGGER, CREATE SEQUENCE, CREATE PROCEDURE, CREATE SYNONYM TO INDUSTRY_BANKING;

BEGIN
    EXECUTE IMMEDIATE 'GRANT EXECUTE ON DBMS_CLOUD TO INDUSTRY_BANKING';
    EXECUTE IMMEDIATE 'GRANT EXECUTE ON DBMS_CLOUD_AI TO INDUSTRY_BANKING';
    EXECUTE IMMEDIATE 'GRANT EXECUTE ON DBMS_CLOUD_AI_AGENT TO INDUSTRY_BANKING';
EXCEPTION
    WHEN OTHERS THEN NULL;
END;
/

-- 2. Create Gemini App User / Runtime Data Worker Account: INDUSTRY_BANKING_APP (Least Privilege, 0M Quota)
DECLARE
    v_count NUMBER;
BEGIN
    SELECT COUNT(*) INTO v_count FROM all_users WHERE username = 'INDUSTRY_BANKING_APP';
    IF v_count = 0 THEN
        EXECUTE IMMEDIATE 'CREATE USER INDUSTRY_BANKING_APP IDENTIFIED BY "&INDUSTRY_BANKING_APP_PASSWORD" DEFAULT TABLESPACE DATA QUOTA 0M ON DATA';
    ELSE
        EXECUTE IMMEDIATE 'ALTER USER INDUSTRY_BANKING_APP ACCOUNT UNLOCK';
    END IF;
END;
/

GRANT CREATE SESSION, CONNECT, CREATE SYNONYM TO INDUSTRY_BANKING_APP;

BEGIN
    EXECUTE IMMEDIATE 'GRANT EXECUTE ON DBMS_CLOUD_AI TO INDUSTRY_BANKING_APP';
EXCEPTION
    WHEN OTHERS THEN NULL;
END;
/

-- 3. Enable ORDS / OAuth 2.0 on INDUSTRY_BANKING and INDUSTRY_BANKING_APP for Oracle AI Database Agent (A2A)
BEGIN
    ORDS_ADMIN.ENABLE_SCHEMA(
        p_enabled             => TRUE,
        p_schema              => 'INDUSTRY_BANKING',
        p_url_mapping_type    => 'BASE_PATH',
        p_url_mapping_pattern => 'industry_banking',
        p_auto_rest_auth      => TRUE
    );
    ORDS_ADMIN.ENABLE_SCHEMA(
        p_enabled             => TRUE,
        p_schema              => 'INDUSTRY_BANKING_APP',
        p_url_mapping_type    => 'BASE_PATH',
        p_url_mapping_pattern => 'industry_banking_app',
        p_auto_rest_auth      => TRUE
    );
EXCEPTION
    WHEN OTHERS THEN NULL;
END;
/

-- 4. Create AFTER LOGON Trigger on INDUSTRY_BANKING_APP so unqualified SQL resolves to INDUSTRY_BANKING
CREATE OR REPLACE TRIGGER INDUSTRY_BANKING_APP.SET_INDUSTRY_BANKING_SCHEMA_TRG
AFTER LOGON ON INDUSTRY_BANKING_APP.SCHEMA
BEGIN
    EXECUTE IMMEDIATE 'ALTER SESSION SET CURRENT_SCHEMA = INDUSTRY_BANKING';
END;
/
