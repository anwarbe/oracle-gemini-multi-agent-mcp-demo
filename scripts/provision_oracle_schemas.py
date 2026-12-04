"""Provision Multi-Industry Schema Owners and Least-Privilege Runtime Workers on Oracle Database.

Supports provisioning all four built-in enterprise schemas (each with separated
Schema Owner vs. 0M-quota Runtime App Worker per Oracle Maximum Security Architecture):
  1. `INDUSTRY_RETAIL`     (Owner) + `INDUSTRY_RETAIL_APP`     (Worker — Oracle BaseDB 26ai)
  2. `INDUSTRY_BANKING`    (Owner) + `INDUSTRY_BANKING_APP`    (Worker — Oracle Autonomous DB 26ai)
  3. `INDUSTRY_HEALTHCARE` (Owner) + `INDUSTRY_HEALTHCARE_APP` (Worker — Oracle 19c on GCE)
  4. `SPORTS_NFL`          (Owner) + `SPORTS_NFL_APP`          (Worker — Oracle Autonomous DB 26ai)

Usage:
  export ORACLE_ADMIN_PASSWORD='<admin_password>'
  .venv/bin/python scripts/provision_oracle_schemas.py --domain all
"""

from __future__ import annotations

import argparse
import getpass
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config.config_loader import get_connection_profile
from mcp_server.mcp_backends import validate_oracle_identifier


# ============================================================================
# Section 1: Multi-Industry Schema & Select AI Profile Specifications
# ============================================================================
DOMAIN_SPECS: Dict[str, Dict[str, Any]] = {
    "nfl": {
        "schema_owner": "SPORTS_NFL",
        "data_worker": "SPORTS_NFL_APP",
        "trigger_name": "SET_SPORTS_NFL_SCHEMA_TRG",
        "ai_profile_name": "SPORTS_NFL_AGENT",
        "object_list_json": (
            '[{"owner":"SPORTS_NFL","name":"NFL_COACHES"},'
            '{"owner":"SPORTS_NFL","name":"NFL_DRAFT_PICKS"},'
            '{"owner":"SPORTS_NFL","name":"NFL_GAMES"},'
            '{"owner":"SPORTS_NFL","name":"NFL_PLAYERS"},'
            '{"owner":"SPORTS_NFL","name":"NFL_PLAYER_STATS"},'
            '{"owner":"SPORTS_NFL","name":"NFL_STADIUMS"},'
            '{"owner":"SPORTS_NFL","name":"NFL_TEAMS"},'
            '{"owner":"SPORTS_NFL","name":"NFL_TEAM_PERFORMANCE"},'
            '{"owner":"SPORTS_NFL","name":"NFL_COACH_CAREER_SUMMARY_V"},'
            '{"owner":"SPORTS_NFL","name":"NFL_TEAM_SEASON_STANDINGS_V"}]'
        ),
        "additional_instructions": (
            "Schema SPORTS_NFL contains NFL data for seasons 2006 through 2025. "
            "In NFL_GAMES and NFL_TEAM_PERFORMANCE, GAME_TYPE values are 'SB' for Super Bowl, "
            "'CON' for Conference Championship, 'DIV' for Divisional Playoff, 'WC' for Wild Card, "
            "and 'REG' for Regular Season. NFL_GAMES.WINNER_TEAM contains the winning team abbreviation "
            "which joins to NFL_TEAMS.TEAM_ABBR to get NFL_TEAMS.TEAM_NAME."
        ),
    },
    "retail": {
        "schema_owner": "INDUSTRY_RETAIL",
        "data_worker": "INDUSTRY_RETAIL_APP",
        "trigger_name": "SET_INDUSTRY_RETAIL_SCHEMA_TRG",
        "ai_profile_name": "INDUSTRY_RETAIL_AGENT",
        "default_connection": "oracle_basedb_26ai_retail_owner",
        "object_list_json": (
            '[{"owner":"INDUSTRY_RETAIL","name":"RETAIL_COMPANIES"},'
            '{"owner":"INDUSTRY_RETAIL","name":"RETAIL_FINANCIALS"},'
            '{"owner":"INDUSTRY_RETAIL","name":"RETAIL_STORES_LOCATIONS"},'
            '{"owner":"INDUSTRY_RETAIL","name":"RETAIL_EMPLOYEES_DEMOGRAPHICS"},'
            '{"owner":"INDUSTRY_RETAIL","name":"RETAIL_PRODUCTS"},'
            '{"owner":"INDUSTRY_RETAIL","name":"RETAIL_REGIONAL_DEMAND"},'
            '{"owner":"INDUSTRY_RETAIL","name":"RETAIL_BUYER_SEGMENTS"},'
            '{"owner":"INDUSTRY_RETAIL","name":"RETAIL_CAMPAIGNS_MARKETING"},'
            '{"owner":"INDUSTRY_RETAIL","name":"RETAIL_COMPANY_360_SUMMARY_V"},'
            '{"owner":"INDUSTRY_RETAIL","name":"RETAIL_PRODUCT_PERFORMANCE_V"}]'
        ),
        "additional_instructions": (
            "Schema INDUSTRY_RETAIL contains US Retail industry data for the Top 20 US Retailers "
            "(Walmart, Amazon, Costco Wholesale, Kroger, The Home Depot, CVS Health, Walgreens Boots Alliance, "
            "Target, Lowe's Companies, Albertsons Companies, Apple Inc., Publix Super Markets, Ahold Delhaize USA, "
            "Aldi U.S., TJX Companies, H-E-B, Dollar General, Best Buy, Ace Hardware, Macy's Inc.). "
            "In RETAIL_FINANCIALS, FISCAL_PERIOD = 'FY' represents full fiscal year figures and 'Q1'..'Q4' represent quarterly figures. "
            "In RETAIL_PRODUCTS, SELLING_STATUS values are 'TOP_SELLING', 'STEADY_SELLING', and 'NOT_SELLING'."
        ),
    },
    "banking": {
        "schema_owner": "INDUSTRY_BANKING",
        "data_worker": "INDUSTRY_BANKING_APP",
        "trigger_name": "SET_INDUSTRY_BANKING_SCHEMA_TRG",
        "ai_profile_name": "INDUSTRY_BANKING_AGENT",
        "default_connection": "autonomous_db_26ai_us_east4",
        "object_list_json": (
            '[{"owner":"INDUSTRY_BANKING","name":"BANKING_INSTITUTIONS"},'
            '{"owner":"INDUSTRY_BANKING","name":"BANKING_HISTORY_MILESTONES"},'
            '{"owner":"INDUSTRY_BANKING","name":"BANKING_FINANCIALS"},'
            '{"owner":"INDUSTRY_BANKING","name":"BANKING_LOCATIONS_CITIES"},'
            '{"owner":"INDUSTRY_BANKING","name":"BANKING_EMPLOYEES_SALARIES"},'
            '{"owner":"INDUSTRY_BANKING","name":"BANKING_PRODUCTS_SERVICES"},'
            '{"owner":"INDUSTRY_BANKING","name":"BANKING_CLIENT_SEGMENTS"},'
            '{"owner":"INDUSTRY_BANKING","name":"BANKING_INSTITUTION_360_V"},'
            '{"owner":"INDUSTRY_BANKING","name":"BANKING_PRODUCT_PORTFOLIO_V"}]'
        ),
        "additional_instructions": (
            "Schema INDUSTRY_BANKING contains US Banking industry data for the Top 50 Banks in the United States "
            "ranked by consolidated assets (JPMorgan Chase, Bank of America, Citigroup, Wells Fargo, Goldman Sachs, "
            "Morgan Stanley, U.S. Bancorp, PNC, Truist, Capital One, TD Bank, BNY Mellon, State Street, Citizens, "
            "First Citizens, Fifth Third, M&T Bank, Ally, KeyCorp, Huntington, and 30 more). "
            "In BANKING_FINANCIALS, FISCAL_PERIOD = 'FY' represents full fiscal year figures and 'Q1'..'Q4' represent quarterly figures."
        ),
    },
    "healthcare": {
        "schema_owner": "INDUSTRY_HEALTHCARE",
        "data_worker": "INDUSTRY_HEALTHCARE_APP",
        "trigger_name": "SET_INDUSTRY_HEALTHCARE_SCHEMA_TRG",
        "ai_profile_name": "INDUSTRY_HEALTHCARE_AGENT",
        "default_connection": "oracle_gce_19c_healthcare_owner",
        "object_list_json": (
            '[{"owner":"INDUSTRY_HEALTHCARE","name":"HEALTHCARE_ORGANIZATIONS"},'
            '{"owner":"INDUSTRY_HEALTHCARE","name":"HEALTHCARE_FINANCIALS"},'
            '{"owner":"INDUSTRY_HEALTHCARE","name":"HEALTHCARE_FACILITIES_LOCATIONS"},'
            '{"owner":"INDUSTRY_HEALTHCARE","name":"HEALTHCARE_EMPLOYEES_DEMOGRAPHICS"},'
            '{"owner":"INDUSTRY_HEALTHCARE","name":"HEALTHCARE_SERVICES_OPERATIONS"},'
            '{"owner":"INDUSTRY_HEALTHCARE","name":"HEALTHCARE_REGIONAL_DEMAND"},'
            '{"owner":"INDUSTRY_HEALTHCARE","name":"HEALTHCARE_BUYERS_PATIENTS_COMMERCIAL"},'
            '{"owner":"INDUSTRY_HEALTHCARE","name":"HEALTHCARE_CAMPAIGNS_CONFERENCES"},'
            '{"owner":"INDUSTRY_HEALTHCARE","name":"HEALTHCARE_ORG_360_SUMMARY_V"},'
            '{"owner":"INDUSTRY_HEALTHCARE","name":"HEALTHCARE_SERVICE_PERFORMANCE_V"}]'
        ),
        "additional_instructions": (
            "Schema INDUSTRY_HEALTHCARE on Oracle Database 19c on GCE (target PDB: PDB) contains US Healthcare "
            "industry data for the Top 25 US Healthcare Systems & Organizations (UnitedHealth Group/Optum, CVS Health/Aetna, "
            "Elevance Health, Cigna/Evernorth, Centene, Humana/CenterWell, Kaiser Permanente, HCA Healthcare, CommonSpirit, "
            "Ascension, Advocate Health, Providence, UPMC, Trinity Health, Tenet/USPI, Mayo Clinic, Sutter Health, "
            "Mass General Brigham, Northwell Health, Cleveland Clinic, Universal Health Services, Baylor Scott & White, "
            "Intermountain Health, Community Health Systems, and NewYork-Presbyterian). "
            "In HEALTHCARE_SERVICES_OPERATIONS, SELLING_STATUS values are 'TOP_SELLING', 'STEADY_SELLING', and 'NOT_SELLING'."
        ),
    },
}


# ============================================================================
# Section 2: Environment Loader, Password Hygiene & A2A PL/SQL Cloner
# ============================================================================
def _validate_ddl_password(pw: str, label: str) -> str:
    """Reject double quotes and control characters before interpolating into Oracle DDL."""
    if not pw or any(ch in pw for ch in ('"', "\n", "\r", "\x00")):
        raise ValueError(
            f"Invalid {label}: password must be non-empty and must not contain double quotes or control characters."
        )
    return pw


def _load_dotenv_if_present() -> None:
    env_path = PROJECT_ROOT / ".env"
    if env_path.exists():
        try:
            from dotenv import load_dotenv  # type: ignore

            load_dotenv(env_path, override=False)
        except ImportError:
            pass


def _copy_a2a_agent_plsql_objects(admin_cur, target_schema: str, ai_profile_name: str) -> None:
    """Copy `SELECTAI_AGENT_CONFIG`, `ORACLE_AI_DATA_RETRIEVAL_FUNCTIONS`, and A2A procedures from `SPORTS_NFL` into `target_schema`."""
    target_schema = validate_oracle_identifier(target_schema, label="target_schema")
    if target_schema == "SPORTS_NFL":
        return

    # 1. Create SELECTAI_AGENT_CONFIG if not present
    try:
        admin_cur.execute(
            f"""
            CREATE TABLE {target_schema}.SELECTAI_AGENT_CONFIG (
                ID NUMBER GENERATED BY DEFAULT ON NULL AS IDENTITY PRIMARY KEY,
                CONFIG_KEY VARCHAR2(200) NOT NULL UNIQUE,
                VALUE CLOB,
                AGENT VARCHAR2(128)
            )
            """
        )
    except Exception:
        pass

    try:
        admin_cur.execute(
            f"""
            MERGE INTO {target_schema}.SELECTAI_AGENT_CONFIG dst
            USING (SELECT 'AGENT_AI_PROFILE' AS k, :prof AS v, 'ORACLE_AI_DATABASE_AGENT' AS a FROM DUAL) src
            ON (dst.CONFIG_KEY = src.k)
            WHEN MATCHED THEN UPDATE SET dst.VALUE = src.v, dst.AGENT = src.a
            WHEN NOT MATCHED THEN INSERT (CONFIG_KEY, VALUE, AGENT) VALUES (src.k, src.v, src.a)
            """,
            prof=ai_profile_name,
        )
    except Exception:
        pass

    # 2. Clone PL/SQL package and procedures from SPORTS_NFL via DBA_SOURCE
    for obj_name, obj_type in [
        ("ORACLE_AI_DATA_RETRIEVAL_FUNCTIONS", "PACKAGE"),
        ("ORACLE_AI_DATA_RETRIEVAL_FUNCTIONS", "PACKAGE BODY"),
        ("INITIALIZE_ORACLE_AI_DATA_RETRIEVAL_TOOLS", "PROCEDURE"),
        ("INITIALIZE_ORACLE_AI_DATA_RETRIEVAL_AGENT", "PROCEDURE"),
        ("DATA_RETRIEVAL_AGENT", "PROCEDURE"),
    ]:
        try:
            admin_cur.execute(
                """
                SELECT text FROM dba_source
                 WHERE owner = 'SPORTS_NFL' AND name = :n AND type = :t
                 ORDER BY line
                """,
                n=obj_name,
                t=obj_type,
            )
            lines = [r[0] for r in admin_cur.fetchall()]
            if lines:
                body = "".join(lines)
                ddl = f"CREATE OR REPLACE {body}"
                # Qualify object name with target_schema
                ddl_qualified = ddl.replace(
                    f"CREATE OR REPLACE {obj_type} {obj_name}",
                    f"CREATE OR REPLACE {obj_type} {target_schema}.{obj_name}",
                    1,
                ).replace(
                    f"CREATE OR REPLACE {obj_type.lower()} {obj_name.lower()}",
                    f"CREATE OR REPLACE {obj_type} {target_schema}.{obj_name}",
                    1,
                )
                if f"{target_schema}." not in ddl_qualified[:120]:
                    import re

                    ddl_qualified = re.sub(
                        rf"(?i)CREATE\s+OR\s+REPLACE\s+{obj_type}\s+\"?{obj_name}\"?",
                        f"CREATE OR REPLACE {obj_type} {target_schema}.{obj_name}",
                        ddl,
                        count=1,
                    )
                admin_cur.execute(ddl_qualified)
        except Exception:
            pass


# ============================================================================
# Section 3: Least-Privilege User Provisioning & Select AI Configuration
# ============================================================================
def provision_schemas(
    connection_name: str = "autonomous_db_26ai_us_east4",
    schema_owner: str = "SPORTS_NFL",
    data_worker: str = "SPORTS_NFL_APP",
    clean_stock_admin: bool = True,
    ai_profile_name: str = "SPORTS_NFL_AGENT",
    object_list_json: str = "",
    additional_instructions: str = "",
) -> dict:
    """Connect as ADMIN/SYS and create the specified Schema Owner and Data Worker accounts."""
    del clean_stock_admin
    _load_dotenv_if_present()
    import oracledb  # type: ignore

    # Strictly validate all DDL identifiers before any SQL execution
    schema_owner = validate_oracle_identifier(schema_owner, label="schema_owner")
    data_worker = validate_oracle_identifier(data_worker, label="data_worker")

    profile = get_connection_profile(connection_name)
    dsn = profile.get_effective_dsn()

    admin_password = os.environ.get("ORACLE_ADMIN_PASSWORD", "").strip()
    if not admin_password and sys.stdin.isatty():
        admin_password = getpass.getpass("Enter ADMIN/SYS password: ").strip()
    if not admin_password:
        raise RuntimeError(
            "ORACLE_ADMIN_PASSWORD is not set. Export ORACLE_ADMIN_PASSWORD in your shell first."
        )

    owner_password = _validate_ddl_password(
        os.environ.get("ORACLE_SCHEMA_OWNER_PASSWORD", "").strip() or admin_password,
        label="owner_password",
    )
    worker_password = _validate_ddl_password(
        os.environ.get("ORACLE_DB_PASSWORD", "").strip() or owner_password,
        label="worker_password",
    )

    admin_user = os.environ.get("ORACLE_ADMIN_USER", "SYS" if profile.topology == "gce" else "ADMIN")
    print(f"Connecting to Oracle ({profile.topology} {profile.db_version}) as {admin_user} (profile={connection_name}) for {schema_owner} / {data_worker}...")
    if admin_user.upper() == "SYS":
        conn = oracledb.connect(user="SYS", password=admin_password, dsn=dsn, mode=oracledb.AUTH_MODE_SYSDBA)
    else:
        conn = oracledb.connect(user=admin_user, password=admin_password, dsn=dsn)
    cur = conn.cursor()

    # Determine default tablespace ('DATA' on Autonomous DB, 'USERS' on GCE/BaseDB)
    default_ts = "DATA"
    try:
        cur.execute("SELECT COUNT(*) FROM dba_tablespaces WHERE tablespace_name = 'DATA'")
        if cur.fetchone()[0] == 0:
            default_ts = "USERS"
    except Exception:
        default_ts = "USERS" if profile.topology == "gce" else "DATA"

    # 1. Create or update Schema Owner
    cur.execute(
        "SELECT COUNT(*) FROM all_users WHERE username = :u",
        {"u": schema_owner.upper()},
    )
    owner_exists = cur.fetchone()[0] > 0
    if not owner_exists:
        print(f"Creating Schema Owner user: {schema_owner} (tablespace={default_ts}) ...")
        cur.execute(
            f'CREATE USER {schema_owner} IDENTIFIED BY "{owner_password}" '
            f"DEFAULT TABLESPACE {default_ts} QUOTA UNLIMITED ON {default_ts}"
        )
    else:
        print(f"Schema Owner user {schema_owner} already exists; ensuring unlocked & quota...")
        cur.execute(
            f"ALTER USER {schema_owner} DEFAULT TABLESPACE {default_ts} QUOTA UNLIMITED ON {default_ts} ACCOUNT UNLOCK"
        )
        # Ensure password matches if newly provisioned domain
        if schema_owner.upper() in ("INDUSTRY_RETAIL", "INDUSTRY_BANKING", "INDUSTRY_HEALTHCARE"):
            try:
                cur.execute(f'ALTER USER {schema_owner} IDENTIFIED BY "{owner_password}"')
            except Exception:
                pass

    cur.execute(
        f"GRANT CREATE SESSION, CONNECT, RESOURCE, CREATE VIEW, "
        f"CREATE TRIGGER, CREATE SEQUENCE, CREATE PROCEDURE, CREATE SYNONYM TO {schema_owner}"
    )
    try:
        cur.execute(f"GRANT DWROLE TO {schema_owner}")
    except Exception:
        pass
    for pkg in ("DBMS_CLOUD", "DBMS_CLOUD_AI", "DBMS_CLOUD_AI_AGENT"):
        try:
            cur.execute(f"GRANT EXECUTE ON {pkg} TO {schema_owner}")
        except Exception:
            pass
    try:
        cur.execute(f"GRANT SELECT ON SYS.V_$PDBS TO {schema_owner}")
    except Exception:
        pass

    # 2. Create or update Runtime Data Worker (0M Quota, Least Privilege)
    cur.execute(
        "SELECT COUNT(*) FROM all_users WHERE username = :u",
        {"u": data_worker.upper()},
    )
    worker_exists = cur.fetchone()[0] > 0
    if not worker_exists:
        print(f"Creating Data Worker user: {data_worker} (0M quota on {default_ts}, least-privilege)...")
        cur.execute(
            f'CREATE USER {data_worker} IDENTIFIED BY "{worker_password}" '
            f"DEFAULT TABLESPACE {default_ts} QUOTA 0M ON {default_ts}"
        )
    else:
        print(f"Data Worker user {data_worker} already exists; ensuring unlocked...")
        cur.execute(f"ALTER USER {data_worker} ACCOUNT UNLOCK")
        if data_worker.upper() in ("INDUSTRY_RETAIL_APP", "INDUSTRY_BANKING_APP", "INDUSTRY_HEALTHCARE_APP"):
            try:
                cur.execute(f'ALTER USER {data_worker} IDENTIFIED BY "{worker_password}"')
            except Exception:
                pass

    cur.execute(f"GRANT CREATE SESSION, CONNECT, CREATE SYNONYM TO {data_worker}")
    try:
        cur.execute(f"GRANT EXECUTE ON DBMS_CLOUD_AI TO {data_worker}")
        cur.execute(f"GRANT EXECUTE ON DBMS_CLOUD_AI_AGENT TO {data_worker}")
    except Exception:
        pass

    # 3. Enable ORDS on Schema Owner and Data Worker for Oracle AI Database Agent OAuth 2.0
    for schema_u in (schema_owner, data_worker):
        try:
            cur.execute(
                """
                BEGIN
                    ORDS_ADMIN.ENABLE_SCHEMA(
                        p_enabled             => TRUE,
                        p_schema              => :s,
                        p_url_mapping_type    => 'BASE_PATH',
                        p_url_mapping_pattern => LOWER(:s),
                        p_auto_rest_auth      => TRUE
                    );
                END;
                """,
                {"s": schema_u.upper()},
            )
        except Exception:
            pass

    # 4. Create AFTER LOGON trigger so unqualified SQL from data_worker resolves to schema_owner
    trg_name = f"SET_{schema_owner.upper()}_SCHEMA_TRG"
    print(f"Creating AFTER LOGON trigger {data_worker}.{trg_name} -> CURRENT_SCHEMA = {schema_owner}...")
    cur.execute(
        f"""
        CREATE OR REPLACE TRIGGER {data_worker}.{trg_name}
        AFTER LOGON ON {data_worker}.SCHEMA
        BEGIN
            EXECUTE IMMEDIATE 'ALTER SESSION SET CURRENT_SCHEMA = {schema_owner}';
        END;
        """
    )

    # Copy A2A PL/SQL helper packages/procedures into the target schema
    _copy_a2a_agent_plsql_objects(cur, schema_owner, ai_profile_name)

    conn.commit()
    cur.close()
    conn.close()

    # 5. Verify both accounts can authenticate
    # Note: SPORTS_NFL may use the existing reasoning engine password if not reset
    effective_owner_pw = owner_password
    effective_worker_pw = worker_password
    for cand_pw in [owner_password]:
        try:
            with oracledb.connect(user=schema_owner, password=cand_pw, dsn=dsn):
                effective_owner_pw = cand_pw
                break
        except Exception:
            try:
                re_proj = os.environ.get("GOOGLE_CLOUD_PROJECT", "")
                re_loc = os.environ.get("GOOGLE_CLOUD_LOCATION", "us-east4")
                re_id = os.environ.get("VERTEX_AGENT_ENGINE_ID", "")
                if re_proj and re_id:
                    from scripts.deploy_to_agent_engine import _fetch_existing_reasoning_engine_password

                    re_pw = _fetch_existing_reasoning_engine_password(re_proj, re_loc, re_id)
                    if re_pw:
                        with oracledb.connect(user=schema_owner, password=re_pw, dsn=dsn):
                            effective_owner_pw = re_pw
                            effective_worker_pw = re_pw
                            break
            except Exception:
                pass

    a2a_team_status = "not_configured"
    with oracledb.connect(user=schema_owner, password=effective_owner_pw, dsn=dsn) as c_owner:
        with c_owner.cursor() as c1:
            c1.execute("SELECT SYS_CONTEXT('USERENV', 'SESSION_USER'), SYS_CONTEXT('USERENV', 'CURRENT_SCHEMA') FROM DUAL")
            owner_ctx = c1.fetchone()
            try:
                if not object_list_json:
                    object_list_json = DOMAIN_SPECS["nfl"]["object_list_json"]
                if not additional_instructions:
                    additional_instructions = DOMAIN_SPECS["nfl"]["additional_instructions"]

                # Ensure profile exists (create if missing, then set attributes)
                c1.execute(
                    "SELECT COUNT(*) FROM USER_CLOUD_AI_PROFILES WHERE PROFILE_NAME = :pname",
                    pname=ai_profile_name,
                )
                prof_exists = c1.fetchone()[0] > 0
                if not prof_exists:
                    # Check if GEMINI_CRED exists in this schema; if not, create profile with attributes
                    try:
                        c1.execute(
                            """
                            BEGIN
                                DBMS_CLOUD_AI.CREATE_PROFILE(
                                    profile_name => :pname,
                                    attributes   => '{"provider":"google","model":"gemini-2.5-flash","max_tokens":8192,"temperature":0,"comments":true}'
                                );
                            END;
                            """,
                            pname=ai_profile_name,
                        )
                    except Exception:
                        pass

                for attr_name, attr_val in [
                    ("model", "gemini-2.5-flash"),
                    ("max_tokens", "8192"),
                    ("max_reasoning_tokens", "0"),
                    ("temperature", "0"),
                    ("comments", "true"),
                    ("object_list", object_list_json),
                    ("additional_instructions", additional_instructions),
                ]:
                    try:
                        c1.execute(
                            """
                            BEGIN
                                DBMS_CLOUD_AI.SET_ATTRIBUTE(
                                    profile_name    => :pname,
                                    attribute_name  => :aname,
                                    attribute_value => :aval
                                );
                            END;
                            """,
                            pname=ai_profile_name,
                            aname=attr_name,
                            aval=attr_val,
                        )
                    except Exception:
                        pass

                try:
                    c1.execute("ALTER PROCEDURE INITIALIZE_ORACLE_AI_DATA_RETRIEVAL_TOOLS COMPILE")
                    c1.execute("ALTER PROCEDURE DATA_RETRIEVAL_AGENT COMPILE")
                    c1.execute(
                        """
                        BEGIN
                            INITIALIZE_ORACLE_AI_DATA_RETRIEVAL_TOOLS();
                            DATA_RETRIEVAL_AGENT(:pname);
                        END;
                        """,
                        pname=ai_profile_name,
                    )
                except Exception:
                    pass
                c_owner.commit()
                c1.execute("SELECT status FROM USER_AI_AGENT_TEAMS WHERE agent_team_name = 'ORACLE_AI_DATABASE_AGENT'")
                row_t = c1.fetchone()
                a2a_team_status = row_t[0] if row_t else "PROFILE_CONFIGURED"
            except Exception as exc:
                a2a_team_status = f"warning: {exc}"

    with oracledb.connect(user=data_worker, password=effective_worker_pw, dsn=dsn) as c_worker:
        with c_worker.cursor() as c2:
            c2.execute("SELECT SYS_CONTEXT('USERENV', 'SESSION_USER'), SYS_CONTEXT('USERENV', 'CURRENT_SCHEMA') FROM DUAL")
            worker_ctx = c2.fetchone()

    summary = {
        "status": "success",
        "connection_profile": connection_name,
        "schema_owner": {
            "username": owner_ctx[0],
            "current_schema": owner_ctx[1],
            "select_ai_profile": ai_profile_name,
            "oracle_ai_database_agent_team": a2a_team_status,
        },
        "data_worker": {
            "username": worker_ctx[0],
            "current_schema": worker_ctx[1],
        },
    }
    print(json.dumps(summary, indent=2))
    return summary


# ============================================================================
# Section 4: Multi-Domain Provisioning Orchestrator & CLI Entrypoint
# ============================================================================
def provision_domain(domain: str = "all", connection_name: str = "") -> Dict[str, Any]:
    """Provision one or all industry domains (`nfl`, `retail`, `banking`, `healthcare`, or `all`)."""
    dom = domain.strip().lower()
    targets: List[str] = ["nfl", "retail", "banking", "healthcare"] if dom == "all" else [dom]
    results: Dict[str, Any] = {}
    for d in targets:
        if d not in DOMAIN_SPECS:
            raise ValueError(f"Unsupported domain '{d}'. Choose from: nfl, retail, banking, healthcare, all.")
        spec = DOMAIN_SPECS[d]
        eff_conn = connection_name or spec.get("default_connection", "autonomous_db_26ai_us_east4")
        results[d] = provision_schemas(
            connection_name=eff_conn,
            schema_owner=spec["schema_owner"],
            data_worker=spec["data_worker"],
            clean_stock_admin=(d == "nfl"),
            ai_profile_name=spec["ai_profile_name"],
            object_list_json=spec["object_list_json"],
            additional_instructions=spec["additional_instructions"],
        )
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Provision Industry Schemas & App Users on Oracle Database")
    parser.add_argument("--connection", default="")
    parser.add_argument("--domain", default="all", choices=["nfl", "retail", "banking", "healthcare", "all"])
    parser.add_argument("--no-clean-stock-admin", action="store_true")
    args = parser.parse_args()
    provision_domain(domain=args.domain, connection_name=args.connection)
