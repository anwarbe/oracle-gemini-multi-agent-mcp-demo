# Multi-Topology Oracle Database & 5-MCP Connection Guide

This platform connects to **any Oracle Database topology and version (`19c`, `21c`, `23ai`, `26ai`)** in Google Cloud (or on-premises via Cloud Interconnect/VPN) through [`config/database_config.yaml`](../config/database_config.yaml) with zero code changes.

---

## 1. Supported Oracle Database Topologies

| Profile Name in `database_config.yaml` | Topology | Versions Supported | Connection Protocol |
| :--- | :--- | :--- | :--- |
| **`oracle_basedb_26ai_retail_app`** *(Default Retail)* | Oracle AI Database 26ai Base Database (`BaseDB`) on Oracle Database@Google Cloud | **19c / 21c / 23ai / 26ai** | Listener TCPS / TCP (`host:1521/pdb_service`) over Private VPC |
| **`autonomous_db_26ai_banking_app`** *(Default Banking)* | Oracle Autonomous AI Database on Oracle Database@Google Cloud | **23ai / 26ai** | ORDS HTTPS (`443`) / Walletless TLS (`1521`) / mTLS (`1522`) |
| **`oracle_gce_19c_healthcare_app`** *(Default Healthcare)* | Self-Managed Oracle Database on Google Compute Engine (GCE VM) | **19c / 21c / 23ai** | Cloud Run Direct VPC Egress → Private VPC (`1521/pdb`) |
| **`autonomous_db_26ai_nfl_app`** *(Default Sports NFL)* | Oracle Autonomous AI Database on Oracle Database@Google Cloud | **23ai / 26ai** | Google Cloud Managed Oracle MCP / mTLS Wallet (`1522`) |
| **`autonomous_db_19c_legacy`** | Oracle Autonomous Data Warehouse / ATP 19c | **19c** | Walletless TLS (`1521`) or mTLS Wallet (`1522`) |
| **`exadata_google_cloud`** | Oracle Exadata Database Service on Oracle Database@Google Cloud | **19c / 23ai / 26ai** | SCAN Listener TCP/TCPS (`scan-host:1521/service_name`) |

### Switching Database Topology
Edit `active_connection` in [`config/database_config.yaml`](../config/database_config.yaml) or export environment variables in your local `.env` (see [`.env.example`](../.env.example)):
```bash
export ORACLE_ACTIVE_CONNECTION=exadata_google_cloud
export ORACLE_EXADATA_USER=MY_APP_USER
export ORACLE_EXADATA_PASSWORD='<password>'
export ORACLE_EXADATA_SCAN_HOST='exadata-scan.us-east4.internal'
export ORACLE_EXADATA_SERVICE='prod_service.us-east4.internal'
```

---

## 2. Five Live Pluggable Oracle MCP Server Backends

Every schema can be routed through any of the 5 live MCP mechanisms (configured in [`config/database_config.yaml`](../config/database_config.yaml) or switched live via `set_schema_mcp_backend`):

1. **`gcp_managed_oracle_mcp` (Google Cloud Managed Oracle DB MCP)**:
   - Module: [`mcp_server/gcp_executesql_client.py`](../mcp_server/gcp_executesql_client.py)
   - Endpoint: `https://oracledatabase.googleapis.com/mcp` (`database_connection_executesql`)
   - Authentication: Google Cloud IAM + Secret Manager credential references.
   - Default for: `SPORTS_NFL` (Autonomous AI Database 26ai).
2. **`oracle_ords_mcp` (Oracle ORDS HTTPS REST-Enabled SQL MCP)**:
   - Module: [`mcp_server/mcp_backends.py`](../mcp_server/mcp_backends.py)
   - Transport: Pure HTTPS (`443`) to Oracle ORDS `_/sql` endpoint — L7 Cloud Armor WAF inspectable with zero SQL*Net port `1521` exposure.
   - Default for: `INDUSTRY_BANKING` (Autonomous AI Database 26ai).
3. **`mcp_toolbox_cloud_run` (Google Cloud MCP Toolbox for Databases)**:
   - Deployment: [`deploy/toolbox_gce/`](../deploy/toolbox_gce/) + [`scripts/deploy_gce_toolbox_mcp.sh`](../scripts/deploy_gce_toolbox_mcp.sh)
   - Transport: Cloud Run (OIDC authenticated) with Direct VPC Egress to private-VPC Oracle instances.
   - Default for: Curated `INDUSTRY_HEALTHCARE` analytics (Oracle 19c on GCE).
4. **`custom_fastmcp` (Custom Python FastMCP + `python-oracledb` Thin Mode)**:
   - Module: [`mcp_server/oracle_mcp_server.py`](../mcp_server/oracle_mcp_server.py)
   - Capabilities: Supports all 4 topologies (`autonomous_db`, `basedb`, `gce`, `exadata`), custom enterprise schemas, and governed DML mutations with before/after JSON audit snapshots.
   - Default for: `INDUSTRY_RETAIL` (BaseDB 26ai).
5. **`oracle_db_mcp_java_toolkit` (Official Oracle Database MCP Java Toolkit)**:
   - Deployment: [`deploy/java_mcp_toolkit/`](../deploy/java_mcp_toolkit/)
   - Capabilities: Official upstream `oracle/mcp` Java server exposing `read-query`, `db-ping`, and `explain-plan` over HTTPS TLS + Bearer token via Cloud Run Direct VPC Egress (`oracle_sqlcl_mcp` is also supported as an optional demo/DBA toggle).
   - Default for: Ad-hoc `INDUSTRY_HEALTHCARE` SQL on GCE.

---

## 3. Switching Gemini Models (`config/model_config.yaml`)

Edit `active_profile` in [`config/model_config.yaml`](../config/model_config.yaml) or export `ORACLE_AGENT_MODEL_PROFILE`:
```bash
# Options: gemini_2_5_pro | gemini_2_5_flash | gemini_2_7_pro | gemini_3_1_pro | gemini_3_5_pro | gemini_4_ultra
export ORACLE_AGENT_MODEL_PROFILE=gemini_3_1_pro
```
*(Legacy alias `NFL_AGENT_MODEL_PROFILE` remains supported for backwards compatibility.)*
