---
name: oracle-db-mcp-operations
description: >
  Operational guide for the Universal Multi-Industry Oracle Database MCP Server supporting
  Oracle Autonomous AI Database (26ai/23ai/19c), Oracle Exadata Database@Google Cloud,
  Oracle AI Database 26ai Base Database (BaseDB), and Oracle Database on GCE across 5 live
  MCP mechanisms, universal schema discovery, and governed DML mutations with audit rollbacks.
---

# Universal Oracle Database MCP Operations Skill

## 1. Supported MCP Backends (`config/database_config.yaml`)
1. **`gcp_managed_oracle_mcp` (`mcp_server/gcp_executesql_client.py`)**:
   - Google Cloud Managed Oracle Database@Google Cloud MCP Server (`https://oracledatabase.googleapis.com/mcp`) using `database_connection_executesql` and Secret Manager credentials (`projects/${GOOGLE_CLOUD_PROJECT}/secrets/...`). Default for `SPORTS_NFL` on Autonomous AI Database 26ai.
2. **`oracle_ords_mcp` (`mcp_server/mcp_backends.py`)**:
   - Oracle ORDS HTTPS REST-Enabled SQL over Port `443` — L7 Cloud Armor WAF inspectable with zero SQL*Net `1521` port exposure. Default for `INDUSTRY_BANKING` on Autonomous AI Database 26ai.
3. **`mcp_toolbox_cloud_run` (`deploy/toolbox_gce/`)**:
   - Google Cloud MCP Toolbox for Databases deployed on Cloud Run with Direct VPC Egress to private VPC Oracle instances. Default for curated `INDUSTRY_HEALTHCARE` analytics on Oracle on GCE.
4. **`custom_fastmcp` (`mcp_server/oracle_mcp_server.py`)**:
   - Python `FastMCP` + `python-oracledb` Thin Mode server supporting all 4 Oracle topologies on Google Cloud (`autonomous_db`, `basedb`, `gce`, `exadata`). Default for `INDUSTRY_RETAIL` on BaseDB 26ai and used for governed DML mutations across all schemas.
5. **`oracle_db_mcp_java_toolkit` (`deploy/java_mcp_toolkit/`)**:
   - Official Oracle Database MCP Java Toolkit (`read-query`, `db-ping`, `explain-plan`) served over HTTPS TLS + Bearer token via Cloud Run VPC Egress. Default for ad-hoc `INDUSTRY_HEALTHCARE` SQL on GCE (`oracle_sqlcl_mcp` is also supported as an optional demo backend).

## 2. Universal & Multi-Industry Read-Only Tools
- **Universal Cross-Schema Discovery**: `list_industry_schema_tables_and_counts(schema)`, `execute_read_only_industry_sql(schema, sql_query)` (supports all 4 built-in schemas plus any custom Oracle schema).
- **Industry-Specific Curated Tools**: `query_retail_analytics_summary`, `query_banking_analytics_summary`, `query_healthcare_analytics_summary`, `query_nfl_analytics_summary`.
- **Live Topology & Benchmarks**: `get_database_topology_and_status`, `set_schema_mcp_backend`, `compare_mcp_backends_live`.

## 3. Governed DML Mutations & Audit Trails
Every mutation tool records a full JSON before/after snapshot in its schema's `*_AUDIT_LOG` table (`RETAIL_AUDIT_LOG`, `BANKING_AUDIT_LOG`, `HEALTHCARE_AUDIT_LOG`, `NFL_AUDIT_LOG`):
- **Retail (`INDUSTRY_RETAIL`)**: `update_retail_company_or_product`
- **Banking (`INDUSTRY_BANKING`)**: `update_banking_institution_or_product`
- **Healthcare (`INDUSTRY_HEALTHCARE`)**: `update_healthcare_organization_or_service`
- **Sports / NFL (`SPORTS_NFL`)**: `update_team_name`, `update_scheduled_game_or_score`, `update_player_profile_or_stats`, `delete_nfl_game`, `restore_deleted_game`
- **Audit Inspection**: `list_recent_audit_logs(schema=..., limit=...)`
