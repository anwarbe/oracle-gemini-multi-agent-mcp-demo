# Google Cloud Well-Architected Framework & GEAP Compliance Guide

This platform is engineered in strict alignment with the [Google Cloud Well-Architected Framework](https://docs.cloud.google.com/architecture/framework) and the [Coordinator Pattern for Agentic AI Systems](https://docs.cloud.google.com/architecture/choose-design-pattern-agentic-ai-system) on the **Gemini Enterprise Agent Platform (GEAP)**.

---

## 1. Pillar-by-Pillar Alignment

### Pillar 1: Operational Excellence
- **Externalized, Zero-Code Configuration**:
  - Model switching across Gemini 2.5, 2.7, 3.1, 3.5, and 4.0 is controlled via [`config/model_config.yaml`](../config/model_config.yaml) (`ORACLE_AGENT_MODEL_PROFILE`).
  - Database topology switching (Autonomous DB 26ai/19c, BaseDB 26ai, Exadata@GCP, Oracle on GCE) and 5-backend MCP routing (`gcp_managed_oracle_mcp`, `oracle_ords_mcp`, `mcp_toolbox_cloud_run`, `custom_fastmcp`, `oracle_db_mcp_java_toolkit`) are controlled via [`config/database_config.yaml`](../config/database_config.yaml).
- **Automated Verification & Reversible Operations**:
  - Every governed DML mutation (`UPDATE` or `DELETE`) across `INDUSTRY_RETAIL`, `INDUSTRY_BANKING`, `INDUSTRY_HEALTHCARE`, and `SPORTS_NFL` automatically writes a before/after JSON snapshot to its schema's `*_AUDIT_LOG` table (`RETAIL_AUDIT_LOG`, `BANKING_AUDIT_LOG`, `HEALTHCARE_AUDIT_LOG`, `NFL_AUDIT_LOG`), enabling audit inspection and rollback (`restore_deleted_game(audit_id)`).

### Pillar 2: Security, Privacy, and Compliance
- **GEAP Model Armor Guardrails (`agents/observability/geap_telemetry.py`)**:
  - `before_model_callback` screens every inbound user prompt against destructive DDL (`DROP TABLE`, `TRUNCATE`, `ALTER SYSTEM`), privilege escalation (`GRANT DBA`), PL/SQL exfiltration packages (`UTL_HTTP`, `UTL_FILE`, `DBMS_LDAP`, `DBMS_SCHEDULER`), and credential-dump prompt injections.
- **Read-Only SQL Validation & Identifier Hygiene (`mcp_server/oracle_mcp_server.py`, `mcp_server/mcp_backends.py`)**:
  - `_validate_read_only_sql()` enforces single-statement `SELECT`/`WITH` execution, blocks stacked queries (`;`), caps SQL length, and blocks privileged Oracle packages across all 4 industry tools, universal cross-schema queries, and live backend benchmarks.
  - `validate_oracle_identifier()` enforces strict Oracle identifier grammar before `ALTER SESSION SET CURRENT_SCHEMA` or dynamic table introspection.
- **Per-User OAuth 2.0 Identity Pass-Through & Least-Privilege Accounts**:
  - Each industry enforces dual-account separation: a Schema Owner (`INDUSTRY_RETAIL`, `INDUSTRY_BANKING`, `INDUSTRY_HEALTHCARE`, `SPORTS_NFL`) and a `0M`-quota Runtime Worker (`*_APP`) with zero DDL privileges.
  - The Marketplace **Oracle AI Database Agent** authenticates users via Oracle's OAuth 2.0 PKCE flow.
- **Secret Manager Integration & HTTPS Enforcement**:
  - All database passwords and toolkit tokens are sourced from Google Cloud Secret Manager or runtime environment variables — never hardcoded in source files.
  - All outbound MCP, ORDS, A2A, and news HTTP clients enforce HTTPS-only endpoints.
  - See [`SECURITY.md`](../SECURITY.md) for the complete threat model and production hardening checklist.

### Pillar 3: Reliability
- **Multi-Topology Resilience (`mcp_server/db_connector.py`)**:
  - Connects via `python-oracledb` Thin Mode with built-in TNS retry settings (`retry_count=20`, `retry_delay=3`).
  - For local offline development/CI only, `ORACLE_ALLOW_SQLITE_FALLBACK=true` enables verified SQLite mirrors for all 4 industry datasets (disabled by default in production so runtime connectivity failures fail closed).
- **Vertex AI + Gemini Enterprise Wire Hygiene (`agents/agent.py`)**:
  - Automatically sanitizes `<a2a_datapart_json>` blobs in multi-turn conversation history and strips `part_metadata` prior to Vertex AI calls so multi-turn A2UI sessions remain reliable.

### Pillar 4: Performance Optimization
- **Indexed Relational Schemas & Analytical Views**:
  - All 4 schemas provide indexed analytical views (`RETAIL_COMPANY_360_SUMMARY_V`, `BANKING_INSTITUTION_360_V`, `HEALTHCARE_ORG_360_SUMMARY_V`, `NFL_TEAM_SEASON_STANDINGS_V`, `NFL_COACH_CAREER_SUMMARY_V`) and pre-aggregated full-year summaries.
- **Single-Hop Coordinator Tools + Specialized Sub-Agents**:
  - High-frequency tools are exposed directly on `root_agent` as well as on specialized sub-agents, reducing LLM round-trip latency.

### Pillar 5: Cost Optimization
- **Task-Appropriate Model Routing (`config/model_config.yaml`)**:
  - High-reasoning tasks (Coordinator, SQL generation, A2UI schema composition) use `gemini-2.5-pro` / `gemini-3.1-pro-preview`, while live web grounding uses fast, cost-efficient `gemini-2.5-flash` / `gemini-3.1-flash-lite-preview`.

---

## 2. Gemini Enterprise Agent Platform (GEAP) Components

| GEAP Component | Implementation in This Repository |
| :--- | :--- |
| **Agent Registry** | Registered in Discovery Engine / Gemini Enterprise via [`scripts/register_in_gemini_enterprise.sh`](../scripts/register_in_gemini_enterprise.sh) with `invocationMode: AUTOMATIC`. |
| **Model Armor** | Implemented in [`agents/observability/geap_telemetry.py`](../agents/observability/geap_telemetry.py) (`screen_prompt_with_model_armor`) and wired into `before_model_callback`. |
| **Monitoring & Tracing** | OpenTelemetry tracing enabled on Vertex AI Agent Engine (`otel_to_cloud=True` in [`scripts/deploy_to_agent_engine.py`](../scripts/deploy_to_agent_engine.py)). |
| **Logging & Auditing** | Structured JSON audit events emitted to Cloud Logging (`geap.oracle_multi_agent`) + transactional database audit records persisted across all 4 `*_AUDIT_LOG` tables. |
