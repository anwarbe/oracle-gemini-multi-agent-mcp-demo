"""High-speed batch loader from local SQLite mirrors into Oracle Database.

Supports loading all four built-in enterprise industry domains across all
supported Oracle topologies on Google Cloud:
  - `retail`     (`INDUSTRY_RETAIL` / `INDUSTRY_RETAIL_APP` — Oracle BaseDB 26ai)
  - `banking`    (`INDUSTRY_BANKING` / `INDUSTRY_BANKING_APP` — Oracle Autonomous DB 26ai)
  - `healthcare` (`INDUSTRY_HEALTHCARE` / `INDUSTRY_HEALTHCARE_APP` — Oracle 19c on GCE)
  - `nfl`        (`SPORTS_NFL` / `SPORTS_NFL_APP` — Oracle Autonomous DB 26ai)
"""

from __future__ import annotations

import argparse
import os
import sqlite3
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config.config_loader import load_database_config
from data.fetch_and_build_banking_dataset import (
    BANKING_SQLITE_DB_PATH,
    build_banking_dataset,
)
from data.fetch_and_build_healthcare_dataset import (
    HEALTHCARE_SQLITE_DB_PATH,
    build_healthcare_dataset,
)
from data.fetch_and_build_nfl_dataset import (
    SQLITE_DB_PATH as NFL_SQLITE_DB_PATH,
    build_nfl_dataset,
)
from data.fetch_and_build_retail_dataset import (
    RETAIL_SQLITE_DB_PATH,
    build_retail_dataset,
)
from mcp_server.db_connector import get_oracle_connection
from mcp_server.mcp_backends import validate_oracle_identifier

# ============================================================================
# Section 1: Domain Table Load Orders & Configuration Registry
# ============================================================================
DDL_SCRIPT_PATH = PROJECT_ROOT / "sql" / "01_create_nfl_schema.sql"

TABLES_IN_LOAD_ORDER: List[str] = [
    "NFL_STADIUMS",
    "NFL_TEAMS",
    "NFL_GAMES",
    "NFL_TEAM_PERFORMANCE",
    "NFL_PLAYERS",
    "NFL_PLAYER_STATS",
    "NFL_COACHES",
    "NFL_DRAFT_PICKS",
]

RETAIL_TABLES_IN_LOAD_ORDER: List[str] = [
    "RETAIL_COMPANIES",
    "RETAIL_FINANCIALS",
    "RETAIL_STORES_LOCATIONS",
    "RETAIL_EMPLOYEES_DEMOGRAPHICS",
    "RETAIL_PRODUCTS",
    "RETAIL_REGIONAL_DEMAND",
    "RETAIL_BUYER_SEGMENTS",
    "RETAIL_CAMPAIGNS_MARKETING",
]

BANKING_TABLES_IN_LOAD_ORDER: List[str] = [
    "BANKING_INSTITUTIONS",
    "BANKING_HISTORY_MILESTONES",
    "BANKING_FINANCIALS",
    "BANKING_LOCATIONS_CITIES",
    "BANKING_EMPLOYEES_SALARIES",
    "BANKING_PRODUCTS_SERVICES",
    "BANKING_CLIENT_SEGMENTS",
]

HEALTHCARE_TABLES_IN_LOAD_ORDER: List[str] = [
    "HEALTHCARE_ORGANIZATIONS",
    "HEALTHCARE_FINANCIALS",
    "HEALTHCARE_FACILITIES_LOCATIONS",
    "HEALTHCARE_EMPLOYEES_DEMOGRAPHICS",
    "HEALTHCARE_SERVICES_OPERATIONS",
    "HEALTHCARE_REGIONAL_DEMAND",
    "HEALTHCARE_BUYERS_PATIENTS_COMMERCIAL",
    "HEALTHCARE_CAMPAIGNS_CONFERENCES",
]

DOMAIN_LOAD_CONFIGS: Dict[str, Dict[str, Any]] = {
    "nfl": {
        "ddl_script": PROJECT_ROOT / "sql" / "01_create_nfl_schema.sql",
        "sqlite_path": NFL_SQLITE_DB_PATH,
        "build_fn": build_nfl_dataset,
        "owner_connection": "autonomous_db_26ai_schema_owner",
        "worker_connection": "autonomous_db_26ai_us_east4",
        "tables": TABLES_IN_LOAD_ORDER,
        "verify_table": "NFL_GAMES",
        "verify_view": "NFL_TEAM_SEASON_STANDINGS_V",
    },
    "retail": {
        "ddl_script": PROJECT_ROOT / "sql" / "05_create_retail_schema.sql",
        "sqlite_path": RETAIL_SQLITE_DB_PATH,
        "build_fn": build_retail_dataset,
        "owner_connection": "oracle_basedb_26ai_retail_owner",
        "worker_connection": "oracle_basedb_26ai_retail_app",
        "tables": RETAIL_TABLES_IN_LOAD_ORDER,
        "verify_table": "RETAIL_COMPANIES",
        "verify_view": "RETAIL_COMPANY_360_SUMMARY_V",
    },
    "banking": {
        "ddl_script": PROJECT_ROOT / "sql" / "08_create_banking_schema.sql",
        "sqlite_path": BANKING_SQLITE_DB_PATH,
        "build_fn": build_banking_dataset,
        "owner_connection": "autonomous_db_26ai_banking_owner",
        "worker_connection": "autonomous_db_26ai_banking_app",
        "tables": BANKING_TABLES_IN_LOAD_ORDER,
        "verify_table": "BANKING_INSTITUTIONS",
        "verify_view": "BANKING_INSTITUTION_360_V",
    },
    "healthcare": {
        "ddl_script": PROJECT_ROOT / "sql" / "11_create_healthcare_schema.sql",
        "sqlite_path": HEALTHCARE_SQLITE_DB_PATH,
        "build_fn": build_healthcare_dataset,
        "owner_connection": "oracle_gce_19c_healthcare_owner",
        "worker_connection": "oracle_gce_19c_healthcare_app",
        "tables": HEALTHCARE_TABLES_IN_LOAD_ORDER,
        "verify_table": "HEALTHCARE_ORGANIZATIONS",
        "verify_view": "HEALTHCARE_ORG_360_SUMMARY_V",
    },
}


# ============================================================================
# Section 2: Oracle DDL Script Executor (SQL + PL/SQL Block Splitter)
# ============================================================================
def _execute_oracle_ddl_script(ora_conn, script_path: Path) -> None:
    """Parse and execute Oracle SQL / PL/SQL blocks from a schema DDL script."""
    import re

    raw_sql = script_path.read_text(encoding="utf-8")
    cleaned_lines = [
        line for line in raw_sql.splitlines() if not line.strip().startswith("--")
    ]
    cleaned_text = "\n".join(cleaned_lines)

    cur = ora_conn.cursor()
    chunks = re.split(r"(?m)^\s*/\s*$", cleaned_text)
    for chunk in chunks:
        c = chunk.strip()
        if not c:
            continue
        plsql_match = re.search(r"(?is)\bBEGIN\b.*?\bEND\s*;", c)
        if plsql_match:
            before_plsql = c[: plsql_match.start()].strip()
            plsql_block = plsql_match.group(0).strip()
            for sub_stmt in before_plsql.split(";"):
                s = sub_stmt.strip()
                if s:
                    cur.execute(s)
            cur.execute(plsql_block)
        else:
            for sub_stmt in c.split(";"):
                s = sub_stmt.strip()
                if s:
                    cur.execute(s)
    ora_conn.commit()
    cur.close()


# ============================================================================
# Section 3: High-Speed Batch Domain Loader & Data-Worker Verification
# ============================================================================
def load_domain_into_oracle(
    domain: str = "nfl",
    connection_name: Optional[str] = None,
    batch_size: int = 5000,
) -> Dict[str, int]:
    """Bulk-load an industry domain dataset (`retail`, `banking`, `healthcare`, or `nfl`) into Oracle Database."""
    dom = domain.strip().lower()
    if dom not in DOMAIN_LOAD_CONFIGS:
        raise ValueError(
            f"Unsupported domain '{domain}'. Valid options: retail, banking, healthcare, nfl"
        )

    spec = DOMAIN_LOAD_CONFIGS[dom]
    sqlite_path: Path = spec["sqlite_path"]
    if not sqlite_path.exists():
        spec["build_fn"]()

    db_cfg = load_database_config()
    target_conn_name = connection_name or spec["owner_connection"]
    db_cfg.active_connection = target_conn_name
    profile = db_cfg.get_active_connection()
    if not profile.password:
        profile.password = (
            os.environ.get("ORACLE_SCHEMA_OWNER_PASSWORD")
            or os.environ.get("ORACLE_DB_PASSWORD")
            or os.environ.get("ORACLE_ADMIN_PASSWORD")
            or ""
        )

    print(
        f"[Oracle Loader:{dom.upper()}] Connecting to '{profile.name}' as Schema Owner '{profile.username}' "
        f"(schema={profile.schema}, topology={profile.topology}, version={profile.db_version}) ..."
    )
    try:
        ora_conn = get_oracle_connection(profile)
    except Exception:
        if os.environ.get("ORACLE_ADMIN_PASSWORD"):
            from scripts.provision_oracle_schemas import provision_domain

            print(f"[Oracle Loader:{dom.upper()}] Provisioning {profile.schema} via ADMIN first...")
            provision_domain(domain=dom)
            ora_conn = get_oracle_connection(profile)
        else:
            raise

    ddl_script: Path = spec["ddl_script"]
    print(f"[Oracle Loader:{dom.upper()}] Executing schema DDL & grants from {ddl_script.name} ...")
    _execute_oracle_ddl_script(ora_conn, ddl_script)

    sqlite_conn = sqlite3.connect(str(sqlite_path))
    sq_cur = sqlite_conn.cursor()
    ora_cur = ora_conn.cursor()

    loaded_counts: Dict[str, int] = {}
    for table in spec["tables"]:
        safe_table = validate_oracle_identifier(table, label="table")
        sq_cur.execute(f"SELECT * FROM {safe_table}")
        all_cols = [desc[0] for desc in sq_cur.description]
        keep_indices = [
            i for i, col in enumerate(all_cols) if col.lower() != "updated_at"
        ]
        col_names = [
            validate_oracle_identifier(all_cols[i], label="column")
            for i in keep_indices
        ]
        raw_rows = sq_cur.fetchall()
        rows = [[r[i] for i in keep_indices] for r in raw_rows]

        bind_placeholders = ", ".join([f":{i + 1}" for i in range(len(col_names))])
        insert_sql = (
            f"INSERT INTO {safe_table} ({', '.join(col_names)}) VALUES ({bind_placeholders})"
        )

        total_inserted = 0
        for idx in range(0, len(rows), batch_size):
            batch = [list(r) for r in rows[idx : idx + batch_size]]
            ora_cur.executemany(insert_sql, batch)
            ora_conn.commit()
            total_inserted += len(batch)

        loaded_counts[table] = total_inserted
        print(f"  - Loaded {table:<32}: {total_inserted:>8,} rows into Oracle ({profile.schema})")

    ora_cur.close()
    sqlite_conn.close()
    ora_conn.close()

    # Refresh Select AI object_list now that tables and views exist
    if os.environ.get("ORACLE_ADMIN_PASSWORD"):
        try:
            from scripts.provision_oracle_schemas import provision_domain

            provision_domain(domain=dom)
        except Exception as exc:
            print(f"[Oracle Loader:{dom.upper()}] Select AI refresh note: {exc}")

    # Post-load verification using the Data Worker account (*_APP)
    try:
        worker_profile = db_cfg.connections.get(spec["worker_connection"])
        if worker_profile:
            if not worker_profile.password:
                worker_profile.password = (
                    os.environ.get("ORACLE_DB_PASSWORD")
                    or os.environ.get("ORACLE_SCHEMA_OWNER_PASSWORD")
                    or os.environ.get("ORACLE_ADMIN_PASSWORD")
                    or ""
                )
            if worker_profile.password:
                w_conn = get_oracle_connection(worker_profile)
                safe_verify_table = validate_oracle_identifier(spec["verify_table"], label="table")
                safe_verify_view = validate_oracle_identifier(spec["verify_view"], label="view")
                with w_conn.cursor() as w_cur:
                    w_cur.execute(f"SELECT COUNT(*) FROM {safe_verify_table}")
                    tbl_cnt = w_cur.fetchone()[0]
                    w_cur.execute(f"SELECT COUNT(*) FROM {safe_verify_view}")
                    view_cnt = w_cur.fetchone()[0]
                w_conn.close()
                print(
                    f"[Oracle Loader:{dom.upper()}] Verified Data Worker '{worker_profile.username}' "
                    f"can query '{worker_profile.schema}.{spec['verify_table']}' ({tbl_cnt:,} rows) "
                    f"and view '{spec['verify_view']}' ({view_cnt:,} rows)."
                )
    except Exception as exc:
        print(f"[Oracle Loader:{dom.upper()}] Note: Data Worker post-check skipped ({exc})")

    return loaded_counts


def load_dataset_into_oracle(
    connection_name: Optional[str] = "autonomous_db_26ai_schema_owner",
    batch_size: int = 5000,
) -> Dict[str, int]:
    """Backwards-compatible loader for the NFL dataset into `SPORTS_NFL`."""
    return load_domain_into_oracle(
        domain="nfl",
        connection_name=connection_name,
        batch_size=batch_size,
    )


# ============================================================================
# Section 4: CLI Entrypoint
# ============================================================================
if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Load Retail, Banking, Healthcare, or NFL datasets into Oracle Database."
    )
    parser.add_argument(
        "--domain",
        default="all",
        choices=["retail", "banking", "healthcare", "nfl", "all"],
        help="Domain to load (retail, banking, healthcare, nfl, or all; default: all)",
    )
    parser.add_argument(
        "--connection",
        default=None,
        help="Optional override connection profile name from config/database_config.yaml",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=5000,
        help="Rows per executemany batch commit (default: 5000)",
    )
    args = parser.parse_args()
    if args.domain == "all":
        for d in ("nfl", "retail", "banking", "healthcare"):
            load_domain_into_oracle(domain=d, batch_size=args.batch_size)
    else:
        load_domain_into_oracle(
            domain=args.domain,
            connection_name=args.connection,
            batch_size=args.batch_size,
        )
