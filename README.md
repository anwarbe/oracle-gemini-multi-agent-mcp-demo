# Oracle AI Database & Gemini Enterprise Multi-Industry, Multi-Agent MCP Platform (ADK 2.0 + A2UI v0.9 + 5 MCP Backends + A2A)

An enterprise **Multi-Industry Conversational Analytics & Governed Data Operations Platform** built with **Google Agent Development Kit (ADK) 2.0**, **A2UI v0.9 / v0.8**, **Model Context Protocol (MCP)**, and **Agent-to-Agent (A2A) v0.3.0** for **Google Cloud Gemini Enterprise** and **Vertex AI Agent Engine**.

Out of the box, the platform orchestrates **4 enterprise industry datasets** (**US Retail**, **US Banking**, **US Healthcare**, and **20-Year NFL Sports**) across **3 live Oracle Database topologies on Google Cloud** and **5 pluggable MCP mechanisms**, and is designed so you can plug in **any custom Oracle schema** via configuration without rewriting agent code.

> **Security First**: All credentials, GCP project IDs, Oracle hostnames, and VPC addresses are externalized via environment variables (`.env.example`) and Google Cloud Secret Manager. Review [`SECURITY.md`](SECURITY.md) before deploying to production.

---

## 1. System Architecture (Coordinator Pattern on GEAP)

### 1.1 Multi-Topology × Multi-MCP Architecture Matrix

| Enterprise Schema | Dataset Scope | Oracle Database Topology | Default MCP Backend (Curated) | Ad-Hoc SQL MCP Backend | Governed DML Audit Log |
| :--- | :--- | :--- | :--- | :--- | :--- |
| 🛒 **`INDUSTRY_RETAIL`** | Top 20 US Retail Leaders (`2,340+` rows, 8 data tables + 2 views) | **Oracle AI Database 26ai Base Database (`BaseDB`)** | **Custom Python FastMCP** (`python-oracledb` Thin Mode) | **Custom Python FastMCP** | `RETAIL_AUDIT_LOG` |
| 🏦 **`INDUSTRY_BANKING`** | Top 50 US Banks (`2,100+` rows, 7 data tables + 2 views) | **Oracle Autonomous AI Database 26ai (`ADB`)** | **Oracle ORDS HTTPS MCP** (Port `443`, L7 WAF Inspectable) | **Oracle ORDS HTTPS MCP** | `BANKING_AUDIT_LOG` |
| 🏥 **`INDUSTRY_HEALTHCARE`** | Top 25 US Healthcare Systems (`3,025+` rows, 8 data tables + 2 views) | **Oracle Database 19c on Google Compute Engine (`GCE`)** | **Google Cloud MCP Toolbox** (Cloud Run Direct VPC Egress) | **Oracle DB MCP Java Toolkit** (HTTPS TLS + Bearer via VPC Egress; optional SQLcl MCP) | `HEALTHCARE_AUDIT_LOG` |
| 🏈 **`SPORTS_NFL`** | 20-Year NFL Analytics, 2006–2025 (`120,359` rows, 8 data tables + 2 views) | **Oracle Autonomous AI Database 26ai (`ADB`)** | **Google Cloud Managed Oracle DB MCP** (`oracledatabase.googleapis.com/mcp`) | **Google Cloud Managed Oracle DB MCP** | `NFL_AUDIT_LOG` |
| 🧩 **Custom Schemas** | Any Oracle `19c / 21c / 23ai / 26ai` schema | **Autonomous DB, BaseDB, Exadata@GCP, GCE, or On-Prem** | Configurable via `config/database_config.yaml` (`list_industry_schema_tables_and_counts` / `execute_read_only_industry_sql`) | Configurable per schema | Optional `*_AUDIT_LOG` |

### 1.2 End-to-End Multi-Agent Reference Architecture (Google Cloud & Oracle)
![Oracle AI Database & Gemini Enterprise Multi-Agent Control Plane Architecture](docs/images/architecture_diagram.jpg)

> **Presenting this architecture?** See the **[Session Guide & Technical Explainer](docs/ORACLE_AI_WORLD_SESSION_GUIDE.md)** for a plain-English 12-minute walkthrough and Q&A talk track.

---

## 2. Built-In Enterprise Industry Datasets

All datasets are built from authoritative public sources and can be loaded into Oracle Database (or queried locally via SQLite mirrors when `ORACLE_ALLOW_SQLITE_FALLBACK=true` is explicitly enabled for offline testing):

### 2.1 US Retail Industry (`INDUSTRY_RETAIL` — Oracle AI Database 26ai BaseDB)
- **Scope**: Top 20 US Retail Leaders (Walmart, Amazon, Costco, Kroger, The Home Depot, CVS Health, Walgreens Boots Alliance, Target, Lowe's, Albertsons, Apple, Publix, Ahold Delhaize USA, Aldi U.S., TJX, H-E-B, Dollar General, Best Buy, Ace Hardware, Macy's) sourced from public SEC 10-K/10-Q filings, NRF Top 100 Retailers, BLS, and US Census Retail Trade benchmarks (**2,340+ rows**).
- **Least-Privilege Accounts**: Schema Owner `INDUSTRY_RETAIL` | Runtime Worker `INDUSTRY_RETAIL_APP` (`0M` tablespace quota + `AFTER LOGON` schema trigger).
- **Tables & Views**: `RETAIL_COMPANIES`, `RETAIL_FINANCIALS`, `RETAIL_STORES_LOCATIONS`, `RETAIL_EMPLOYEES_DEMOGRAPHICS`, `RETAIL_PRODUCTS` (`TOP_SELLING`, `STEADY_SELLING`, `NOT_SELLING`), `RETAIL_REGIONAL_DEMAND`, `RETAIL_BUYER_SEGMENTS`, `RETAIL_CAMPAIGNS_MARKETING`, `RETAIL_AUDIT_LOG`, `RETAIL_COMPANY_360_SUMMARY_V`, `RETAIL_PRODUCT_PERFORMANCE_V`.

### 2.2 US Banking Industry (`INDUSTRY_BANKING` — Oracle Autonomous AI Database 26ai)
- **Scope**: Top 50 Banks in the United States ranked `#1–#50` by consolidated assets (JPMorgan Chase, Bank of America, Citigroup, Wells Fargo, Goldman Sachs, Morgan Stanley, U.S. Bancorp, PNC, Truist, Capital One, and 40 more) sourced from Federal Reserve, FDIC Summary of Deposits, SEC 10-K filings, and BLS (**2,100+ rows**).
- **Least-Privilege Accounts**: Schema Owner `INDUSTRY_BANKING` | Runtime Worker `INDUSTRY_BANKING_APP` (`0M` quota).
- **Tables & Views**: `BANKING_INSTITUTIONS`, `BANKING_HISTORY_MILESTONES`, `BANKING_FINANCIALS`, `BANKING_LOCATIONS_CITIES`, `BANKING_EMPLOYEES_SALARIES`, `BANKING_PRODUCTS_SERVICES`, `BANKING_CLIENT_SEGMENTS`, `BANKING_AUDIT_LOG`, `BANKING_INSTITUTION_360_V`, `BANKING_PRODUCT_PORTFOLIO_V`.

### 2.3 US Healthcare Industry (`INDUSTRY_HEALTHCARE` — Oracle Database 19c on GCE)
- **Scope**: Top 25 US Healthcare Systems & Integrated Delivery Networks (UnitedHealth Group/Optum, HCA Healthcare, Kaiser Permanente, CommonSpirit Health, Ascension, Providence, UPMC, Advocate Health, Mayo Clinic, Cleveland Clinic, and 15 more) sourced from CMS HCRIS, AHA Annual Survey, SEC 10-K/Form 990 filings, and BLS OEWS (**3,025+ rows**).
- **Least-Privilege Accounts**: Schema Owner `INDUSTRY_HEALTHCARE` | Runtime Worker `INDUSTRY_HEALTHCARE_APP` (`0M` quota).
- **Tables & Views**: `HEALTHCARE_ORGANIZATIONS`, `HEALTHCARE_FINANCIALS`, `HEALTHCARE_FACILITIES_LOCATIONS`, `HEALTHCARE_EMPLOYEES_DEMOGRAPHICS`, `HEALTHCARE_SERVICES_OPERATIONS`, `HEALTHCARE_REGIONAL_DEMAND`, `HEALTHCARE_BUYERS_PATIENTS_COMMERCIAL`, `HEALTHCARE_CAMPAIGNS_CONFERENCES`, `HEALTHCARE_AUDIT_LOG`, `HEALTHCARE_ORG_360_SUMMARY_V`, `HEALTHCARE_SERVICE_PERFORMANCE_V`.

### 2.4 Sports & Media: 20-Year NFL Analytics (`SPORTS_NFL` — Oracle Autonomous AI Database 26ai)
- **Scope**: 20 seasons (`2006–2025`) of real NFL data fetched from official GSIS releases ([`nflverse-data`](https://github.com/nflverse/nflverse-data)) and ESPN's public API (**120,359 rows**): `NFL_TEAMS` (32), `NFL_STADIUMS` (50), `NFL_GAMES` (5,431), `NFL_TEAM_PERFORMANCE` (10,862), `NFL_PLAYERS` (24,854), `NFL_PLAYER_STATS` (63,157), `NFL_COACHES` (10,862), `NFL_DRAFT_PICKS` (5,111), `NFL_AUDIT_LOG`, `NFL_COACH_CAREER_SUMMARY_V`, `NFL_TEAM_SEASON_STANDINGS_V`.
- **Least-Privilege Accounts**: Schema Owner `SPORTS_NFL` | Runtime Worker `SPORTS_NFL_APP` (`0M` quota).

---

## 3. Adding Your Own Industry or Enterprise Schema

Because the MCP engine, SQL validator, and A2UI dashboard builder are schema-agnostic, you can onboard a new domain (e.g., `INDUSTRY_MANUFACTURING`, `INDUSTRY_ENERGY`, `INDUSTRY_TELECOM`) in 3 steps:

1. **Add a Connection Profile** in [`config/database_config.yaml`](config/database_config.yaml) pointing to your Oracle ADB, BaseDB, Exadata, GCE, or On-Premises instance using `${ENV_VAR}` placeholders.
2. **Provision Least-Privilege Accounts**: Follow the dual-account pattern in `sql/04_create_retail_schemas_and_grants.sql` (`<SCHEMA>` owner + `<SCHEMA>_APP` runtime worker with `0M` tablespace quota).
3. **Query & Visualize Immediately**: Use the built-in universal tools with zero extra Python code:
   - `list_industry_schema_tables_and_counts(schema="YOUR_SCHEMA")`
   - `execute_read_only_industry_sql(schema="YOUR_SCHEMA", sql_query="SELECT ...")`
   - `generate_custom_sql_chart_a2ui(sql_query="SELECT ...", title="...", chart_type="bar", schema="YOUR_SCHEMA")`

---

## 4. Quickstart & Setup Guide

### 4.1 Initialize Python Virtual Environment & Local Environment File
```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env
# Edit .env with your own GCP Project ID, Oracle DSNs, and credentials (.env is gitignored)
```

### 4.2 Provision Least-Privilege Oracle Schemas & Load All 4 Industry Datasets
```bash
# 1. Provision Schema Owners + 0M-Quota *_APP Data Workers across all 4 industries
export ORACLE_ADMIN_PASSWORD='<your_admin_password>'
.venv/bin/python scripts/provision_oracle_schemas.py --domain all

# 2. Build local verified datasets and bulk-load into Oracle Database
.venv/bin/python data/load_into_oracle.py --domain all
# Or load a single domain: --domain retail | banking | healthcare | nfl
```

### 4.3 Configure Models, Database Topologies & MCP Backends
- **Switch Gemini Model (`2.5`, `2.7`, `3.1`, `3.5`, `4.0`)**: Edit [`config/model_config.yaml`](config/model_config.yaml) or export `ORACLE_AGENT_MODEL_PROFILE=gemini_3_1_pro`.
- **Switch Oracle Database Topology (`autonomous_db`, `basedb`, `exadata`, `gce`)**: Edit [`config/database_config.yaml`](config/database_config.yaml) or export `ORACLE_ACTIVE_CONNECTION`.
- **Switch MCP Backend at Runtime**: Call `set_schema_mcp_backend(schema="INDUSTRY_RETAIL", backend="oracle_ords_mcp")` or benchmark all backends live via `compare_mcp_backends_live`.

### 4.4 Run Automated Verification & Security Guardrail Tests
```bash
.venv/bin/pytest -v \
  tests/test_a2ui_builder.py \
  tests/test_config_loader.py \
  tests/test_oracle_java_mcp_toolkit.py \
  tests/test_nfl_dataset_integrity.py \
  tests/test_security_guardrails.py
```

### 4.5 Deploy to Vertex AI Agent Engine & Register in Gemini Enterprise
```bash
# 1. Preview the deployment manifest (dry run — zero cloud changes)
.venv/bin/python scripts/deploy_to_agent_engine.py --dry-run

# 2. Deploy the ADK 2.0 Multi-Industry Coordinator to Vertex AI Agent Engine
export GOOGLE_CLOUD_PROJECT="<your-gcp-project-id>"
export GOOGLE_CLOUD_PROJECT_NUMBER="<your-gcp-project-number>"
export GEMINI_ENTERPRISE_APP_ID="<your-gemini-enterprise-app-id>"
.venv/bin/python scripts/deploy_to_agent_engine.py --project-id "$GOOGLE_CLOUD_PROJECT" --location us-east4

# 3. Register the Reasoning Engine inside Gemini Enterprise
./scripts/register_in_gemini_enterprise.sh \
  "projects/${GOOGLE_CLOUD_PROJECT_NUMBER}/locations/us-east4/reasoningEngines/<ENGINE_ID>"
```

---

## 5. Repository Structure

| Path | Purpose |
| :--- | :--- |
| [`agents/`](agents/) | ADK 2.0 Root Coordinator (`agent.py`), 4 specialized sub-agents (`subagents/`), GEAP Model Armor telemetry (`observability/`), and dual-branded A2UI v0.9/v0.8 visual builder (`a2ui_builder.py`). |
| [`mcp_server/`](mcp_server/) | Universal Oracle Database MCP Server (`oracle_mcp_server.py`), 5 pluggable MCP backend adapters (`mcp_backends.py`), Google Cloud Managed Oracle ExecuteSql client (`gcp_executesql_client.py`), and multi-topology connector (`db_connector.py`). |
| [`config/`](config/) | Externalized YAML configuration (`database_config.yaml`, `model_config.yaml`) and dotenv-aware loader (`config_loader.py`). |
| [`sql/`](sql/) | Least-privilege user grants, table/view DDL, and optional Select AI profiles for all 4 industries (`00`–`12`). |
| [`data/`](data/) | Public-source dataset builders for Retail, Banking, Healthcare, and NFL + high-speed Oracle batch loader (`load_into_oracle.py`). |
| [`deploy/`](deploy/) | Cloud Run manifests for Google Cloud MCP Toolbox (`toolbox_gce/`) and the Oracle DB MCP Java Toolkit (`java_mcp_toolkit/`). |
| [`skills/`](skills/) | Domain analytics and operations skills (`retail`, `banking`, `healthcare`, `nfl`, `oracle-db-mcp-operations`, `oracle-marketplace-a2a-auth`, `a2ui-oracle-gcp-branding`). |
| [`scripts/`](scripts/) | Schema provisioning, OAuth 2.0 A2A registration, Cloud Run deployment, Vertex AI Agent Engine deployment, and Gemini Enterprise registration helpers. |
| [`tests/`](tests/) | Unit, A2UI schema compliance, MCP adapter, dataset integrity, and security guardrail test suites. |

---

## 6. Complete Documentation Index

- **[Security Architecture & Production Hardening Guide](SECURITY.md)**
- **[Session Guide & Technical Explainer (10–15 Min Talk Track)](docs/ORACLE_AI_WORLD_SESSION_GUIDE.md)**
- **[Google Cloud Well-Architected & GEAP Guide](docs/ARCHITECTURE_WELL_ARCHITECTED.md)**
- **[Multi-Topology Oracle Database & 5-MCP Connection Guide](docs/MULTI_TOPOLOGY_CONNECTION_GUIDE.md)**
- **[Oracle AI Database Agent (Marketplace) Setup & OAuth 2.0 Guide](docs/ORACLE_MARKETPLACE_AGENT_SETUP.md)**
- **[Live Multi-Industry Demo Playbook (Copy-Paste Prompts)](docs/DEMO_PLAYBOOK.md)**
