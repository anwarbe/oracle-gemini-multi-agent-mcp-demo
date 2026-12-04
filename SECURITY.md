# Security Policy & Architecture Hardening Guide

This repository is a reference implementation for orchestrating **Google Cloud Gemini Enterprise (ADK 2.0 + A2UI + MCP + A2A)** across **Oracle Database on Google Cloud** (Autonomous AI Database 26ai, Base Database Service 26ai, Exadata Database@Google Cloud, and Oracle Database on GCE).

---

## 1. Defense-in-Depth Controls Built Into This Repository

1. **Zero Hardcoded Credentials or Infrastructure Secrets**:
   - All database passwords, OAuth 2.0 client secrets, and MCP Bearer tokens are resolved at runtime via **Google Cloud Secret Manager** or local `.env` variables (gitignored).
   - Never commit `.env`, Oracle mTLS wallets (`*.zip`, `*.sso`, `*.p12`, `*.jks`), OCI API private keys (`*.pem`, `*.key`), or Google Cloud service account keys (`*.json`).

2. **Dual-Account Least-Privilege Oracle Schema Separation**:
   - Each industry domain enforces two separated Oracle database accounts:
     - **Schema Owner** (e.g., `INDUSTRY_RETAIL`, `INDUSTRY_BANKING`, `INDUSTRY_HEALTHCARE`, `SPORTS_NFL`): Owns tables, indexes, and views; used **only** for offline DDL/ETL provisioning.
     - **Runtime Data Worker** (e.g., `*_APP`): Assigned **`0M` tablespace quota** and granted only `CREATE SESSION` + object-level `SELECT`/`INSERT`/`UPDATE`/`DELETE` on domain tables. An `AFTER LOGON` trigger maps `CURRENT_SCHEMA` automatically. Even if compromised, the runtime user physically cannot execute `DROP TABLE`, `ALTER TABLE`, or `CREATE USER`.

3. **GEAP Model Armor & SQL Guardrails (`agents/observability/geap_telemetry.py` & `mcp_server/oracle_mcp_server.py`)**:
   - **`before_model_callback`**: Screens every inbound user prompt before it reaches Gemini for prompt-injection attempts, credential exfiltration phrases, destructive DDL (`DROP`, `TRUNCATE`, `ALTER SYSTEM`, `GRANT DBA`), and Oracle network/OS exfiltration packages (`UTL_HTTP`, `UTL_FILE`, `UTL_TCP`, `UTL_INADDR`, `DBMS_LDAP`, `DBMS_SCHEDULER`, `DBMS_JAVA`, `SYS.USER$`).
   - **Strict Read-Only SQL Validator (`_validate_read_only_sql`)**: Every ad-hoc read-only SQL tool across all four industries—plus the live MCP benchmarking tool (`compare_mcp_backends_live`)—enforces:
     - Query must begin with `SELECT` or `WITH` (CTE) after stripping leading comments.
     - Rejects stacked multi-statements (`;` outside string literals).
     - Blocks all DML/DDL/DCL/PLSQL keywords and dangerous Oracle system packages.
   - **Strict Oracle Identifier Validation**: Schema and table names interpolated into `ALTER SESSION SET CURRENT_SCHEMA` or table allowlists are validated against `^[A-Z][A-Z0-9_$#]{0,127}$` and explicit domain allowlists.
   - **Safe Bind Parameterization**: All curated SQL and governed DML statements use `:bind_param` placeholders; remote MCP bind interpolation safely escapes quotes, strips NUL bytes, rejects non-finite floats, and uses callback-based regex substitution to eliminate backslash backreference injection.

4. **Governed DML Mutations & Automatic Audit Snapshots**:
   - Every write operation (`UPDATE` / `DELETE`) executes inside a transaction and writes a full JSON `BEFORE` and `AFTER` snapshot to the domain's `*_AUDIT_LOG` table (`RETAIL_AUDIT_LOG`, `BANKING_AUDIT_LOG`, `HEALTHCARE_AUDIT_LOG`, `NFL_AUDIT_LOG`), enabling deterministic rollback.
   - Set `allow_dml_mutations: false` in `config/database_config.yaml` to enforce global read-only mode.

5. **Network Isolation & Zero `0.0.0.0/0` SQL*Net Exposure**:
   - **Google Cloud Managed Oracle MCP** connects privately over Private Service Connect Interfaces (PSC-I).
   - **Oracle ORDS HTTPS MCP** communicates strictly over TLS 1.3 (`443`), allowing L7 Web Application Firewall inspection (**Google Cloud Armor** / **Apigee**) with **zero** SQL*Net (`1521`) firewall exposure.
   - **Cloud Run MCP Toolbox & Oracle DB MCP Java Toolkit** use **Cloud Run Direct VPC Egress (`private-ranges-only`)** with mandatory Cloud Run IAM OIDC authentication (`--no-allow-unauthenticated`), plus a secondary Bearer token (`-DuserAuth.enabled=true`) and explicit read-only tool allowlist (`read-query,db-ping,explain-plan`) on the Java Toolkit sidecar.
   - All outbound HTTPS calls (A2A endpoints, live news feeds) enforce `https://` scheme validation to prevent SSRF.

---

## 2. Production Hardening Checklist Before Deploying

- [ ] **Restrict Cloud Run Ingress**: Change `run.googleapis.com/ingress` in `deploy/toolbox_gce/cloudrun_service.yaml` from `all` to `internal-and-cloud-load-balancing` behind an External Application Load Balancer with a **Google Cloud Armor** WAF policy.
- [ ] **Dedicated Least-Privilege Service Accounts**: Replace the default Compute Engine service account in `deploy/toolbox_gce/cloudrun_service.yaml` and `scripts/deploy_gce_toolbox_mcp.sh` with dedicated, minimal-IAM service accounts per service.
- [ ] **Separate Secrets per Industry Schema**: Store a unique strong password per database user (`SPORTS_NFL_APP`, `INDUSTRY_RETAIL_APP`, `INDUSTRY_BANKING_APP`, `INDUSTRY_HEALTHCARE_APP`) in separate Secret Manager secrets and enable automatic rotation.
- [ ] **Enable Oracle Patching & Encryption**: Keep Oracle Databases on the latest **Oracle AI Database 26ai** quarterly Release Update (RU) and Monthly Recommended Patch (MRP), enforce TLS/mTLS (`TCPS`) on all listeners, and run periodic assessments with **Oracle Data Safe** or **DBSAT**.
- [ ] **Verify Cloud Run & Vertex AI IAM**: Never grant `allUsers` or `allAuthenticatedUsers` `roles/run.invoker`.

---

## 3. Reporting a Vulnerability

If you discover a security issue in this repository, please open a private security advisory on GitHub (**Security → Advisories → Report a vulnerability**) rather than posting exploit details in a public issue.
