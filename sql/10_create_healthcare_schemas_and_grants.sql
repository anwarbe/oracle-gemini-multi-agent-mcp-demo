-- =============================================================================
-- 10_create_healthcare_schemas_and_grants.sql
-- Run as SYSDBA / PDBADMIN on Oracle Database on GCE (target PDB: PDB)
-- or as ADMIN on Oracle Autonomous AI Database BEFORE running
-- 11_create_healthcare_schema.sql or data/load_into_oracle.py --domain healthcare.
--
-- Creates two least-privilege separated database accounts per Oracle Maximum
-- Security Architecture (MSA) & Google Cloud Well-Architected Security Pillar:
--   1. INDUSTRY_HEALTHCARE     (Admin / Schema Owner: owns all HEALTHCARE_* tables, indexes, and views)
--   2. INDUSTRY_HEALTHCARE_APP (Gemini App User / Data Worker: runtime account for MCP, ADK 2.0, and A2A)
-- =============================================================================

-- Ensure session is inside the Pluggable Database (PDB) when running on Oracle on GCE
BEGIN
    IF SYS_CONTEXT('USERENV', 'CON_NAME') = 'CDB$ROOT' THEN
        EXECUTE IMMEDIATE 'ALTER SESSION SET CONTAINER = PDB';
    END IF;
EXCEPTION
    WHEN OTHERS THEN NULL;
END;
/

-- 1. Create Admin / Schema Owner: INDUSTRY_HEALTHCARE
DECLARE
    v_count NUMBER;
    v_ts    VARCHAR2(30) := 'USERS';
BEGIN
    SELECT COUNT(*) INTO v_count FROM dba_tablespaces WHERE tablespace_name = 'DATA';
    IF v_count > 0 THEN
        v_ts := 'DATA';
    END IF;

    SELECT COUNT(*) INTO v_count FROM all_users WHERE username = 'INDUSTRY_HEALTHCARE';
    IF v_count = 0 THEN
        EXECUTE IMMEDIATE 'CREATE USER INDUSTRY_HEALTHCARE IDENTIFIED BY "&INDUSTRY_HEALTHCARE_PASSWORD" DEFAULT TABLESPACE ' || v_ts || ' QUOTA UNLIMITED ON ' || v_ts;
    ELSE
        EXECUTE IMMEDIATE 'ALTER USER INDUSTRY_HEALTHCARE IDENTIFIED BY "&INDUSTRY_HEALTHCARE_PASSWORD" DEFAULT TABLESPACE ' || v_ts || ' QUOTA UNLIMITED ON ' || v_ts || ' ACCOUNT UNLOCK';
    END IF;
END;
/

GRANT CREATE SESSION, CONNECT, RESOURCE, CREATE VIEW, CREATE TRIGGER, CREATE SEQUENCE, CREATE PROCEDURE, CREATE SYNONYM, UNLIMITED TABLESPACE TO INDUSTRY_HEALTHCARE;

BEGIN
    EXECUTE IMMEDIATE 'GRANT DWROLE TO INDUSTRY_HEALTHCARE';
EXCEPTION
    WHEN OTHERS THEN NULL;
END;
/

BEGIN
    EXECUTE IMMEDIATE 'GRANT EXECUTE ON DBMS_CLOUD TO INDUSTRY_HEALTHCARE';
    EXECUTE IMMEDIATE 'GRANT EXECUTE ON DBMS_CLOUD_AI TO INDUSTRY_HEALTHCARE';
    EXECUTE IMMEDIATE 'GRANT EXECUTE ON DBMS_CLOUD_AI_AGENT TO INDUSTRY_HEALTHCARE';
EXCEPTION
    WHEN OTHERS THEN NULL;
END;
/

-- 2. Create Gemini App User / Runtime Data Worker Account: INDUSTRY_HEALTHCARE_APP (Least Privilege, 0M Quota)
DECLARE
    v_count NUMBER;
    v_ts    VARCHAR2(30) := 'USERS';
BEGIN
    SELECT COUNT(*) INTO v_count FROM dba_tablespaces WHERE tablespace_name = 'DATA';
    IF v_count > 0 THEN
        v_ts := 'DATA';
    END IF;

    SELECT COUNT(*) INTO v_count FROM all_users WHERE username = 'INDUSTRY_HEALTHCARE_APP';
    IF v_count = 0 THEN
        EXECUTE IMMEDIATE 'CREATE USER INDUSTRY_HEALTHCARE_APP IDENTIFIED BY "&INDUSTRY_HEALTHCARE_APP_PASSWORD" DEFAULT TABLESPACE ' || v_ts || ' QUOTA 0M ON ' || v_ts;
    ELSE
        EXECUTE IMMEDIATE 'ALTER USER INDUSTRY_HEALTHCARE_APP IDENTIFIED BY "&INDUSTRY_HEALTHCARE_APP_PASSWORD" DEFAULT TABLESPACE ' || v_ts || ' QUOTA 0M ON ' || v_ts || ' ACCOUNT UNLOCK';
    END IF;
END;
/

GRANT CREATE SESSION, CONNECT, CREATE SYNONYM TO INDUSTRY_HEALTHCARE_APP;

BEGIN
    EXECUTE IMMEDIATE 'GRANT EXECUTE ON DBMS_CLOUD_AI TO INDUSTRY_HEALTHCARE_APP';
EXCEPTION
    WHEN OTHERS THEN NULL;
END;
/

-- 3. Enable ORDS / OAuth 2.0 if ORDS is installed
BEGIN
    EXECUTE IMMEDIATE 'BEGIN ORDS_ADMIN.ENABLE_SCHEMA(p_enabled => TRUE, p_schema => ''INDUSTRY_HEALTHCARE'', p_url_mapping_type => ''BASE_PATH'', p_url_mapping_pattern => ''industry_healthcare'', p_auto_rest_auth => TRUE); END;';
    EXECUTE IMMEDIATE 'BEGIN ORDS_ADMIN.ENABLE_SCHEMA(p_enabled => TRUE, p_schema => ''INDUSTRY_HEALTHCARE_APP'', p_url_mapping_type => ''BASE_PATH'', p_url_mapping_pattern => ''industry_healthcare_app'', p_auto_rest_auth => TRUE); END;';
EXCEPTION
    WHEN OTHERS THEN NULL;
END;
/

-- 4. Create AFTER LOGON Trigger on INDUSTRY_HEALTHCARE_APP so unqualified SQL resolves to INDUSTRY_HEALTHCARE
CREATE OR REPLACE TRIGGER INDUSTRY_HEALTHCARE_APP.SET_INDUSTRY_HEALTHCARE_SCHEMA_TRG
AFTER LOGON ON INDUSTRY_HEALTHCARE_APP.SCHEMA
BEGIN
    EXECUTE IMMEDIATE 'ALTER SESSION SET CURRENT_SCHEMA = INDUSTRY_HEALTHCARE';
END;
/
