# Live Multi-Industry Demo Playbook (Gemini Enterprise & ADK Web)

Use these copy-paste prompts inside **Gemini Enterprise** or `adk web` to demonstrate every capability of the **Multi-Industry Oracle & Gemini Enterprise MCP Platform** across **Retail**, **Banking**, **Healthcare**, and **Sports/NFL**.

---

## Scene 1: Active Multi-Topology & 5-MCP Infrastructure Matrix
> **Prompt 1 (Topology Discovery)**:
> *"Show me all active Oracle database topologies, schemas, and MCP mechanisms configured in this platform, and list the table counts across Retail, Banking, Healthcare, and NFL."*

**Expected Outcome**:
- Calls `get_database_topology_and_status` and schema listing tools across **Oracle BaseDB 26ai** (`INDUSTRY_RETAIL`), **Oracle Autonomous AI Database 26ai** (`INDUSTRY_BANKING` & `SPORTS_NFL`), and **Oracle Database 19c on GCE** (`INDUSTRY_HEALTHCARE`).
- Displays the co-branded **Oracle × Google Cloud × Gemini Enterprise** header banner and active 3-Topology × 5-MCP matrix.

---

## Scene 2: US Retail Analytics on Oracle BaseDB 26ai (`INDUSTRY_RETAIL` via FastMCP)
> **Prompt 2 (Retail Bar Chart + KPI Ribbon)**:
> *"Show me the top 10 US retail leaders by FY2024 revenue from `INDUSTRY_RETAIL` on Oracle BaseDB 26ai as a vibrant bar chart and interactive table."*

> **Prompt 3 (Retail Product Velocity)**:
> *"Compare top-selling vs. not-selling products for Walmart (`WMT`) and Target (`TGT`) and chart the results."*

**Expected Outcome**:
- Routes to `INDUSTRY_RETAIL` via `custom_fastmcp` (`python-oracledb` Thin Mode).
- Emits an A2UI surface with the **Live Data Engine: Oracle BaseDB 26ai** KPI badge, VegaChart, ranked highlights, and sortable DataGrid.

---

## Scene 3: US Banking Analytics on Oracle Autonomous AI DB (`INDUSTRY_BANKING` via ORDS HTTPS MCP)
> **Prompt 4 (Banking Donut Chart over HTTPS 443)**:
> *"Show the top 8 US banks by consolidated assets in FY2024 from `INDUSTRY_BANKING` using a donut chart and summarize their CET1 capital ratios and founders."*

**Expected Outcome**:
- Routes through **Oracle ORDS HTTPS REST-Enabled SQL MCP** (Port `443`, L7 Cloud Armor WAF inspectable, zero SQL*Net exposure).
- Renders a vibrant donut chart with percentage shares and `LIVE DATA ENGINE: Oracle Autonomous DB • Oracle ORDS HTTPS MCP`.

---

## Scene 4: US Healthcare Systems on Oracle 19c on GCE (`INDUSTRY_HEALTHCARE` via MCP Toolbox & Java Toolkit)
> **Prompt 5 (Healthcare Regional Demand & Conferences)**:
> *"Rank the top 10 US healthcare systems by FY2024 revenue from `INDUSTRY_HEALTHCARE` on Oracle Database on GCE as a horizontal bar chart, and show which regions have the highest patient demand."*

**Expected Outcome**:
- Routes through **Google Cloud MCP Toolbox** (Cloud Run Direct VPC Egress) for curated analytics and **Oracle DB MCP Java Toolkit** (HTTPS TLS + Bearer) for ad-hoc SQL.
- Renders `LIVE DATA ENGINE: Oracle on GCE`.

---

## Scene 5: Cross-Industry Executive Comparison (All 4 Industries in One Turn)
> **Prompt 6 (4-Industry Executive Pie/Bar Comparison)**:
> *"Show me the top 3 leaders from each of our 4 industries (Retail, Banking, Healthcare, and NFL Championships) and plot their percentage share vs. the top 10 in each field."*

**Expected Outcome**:
- Orchestrates live queries across all 3 Oracle Database topologies in one conversation turn and renders rich A2UI charts with executive comparative takeaways.

---

## Scene 6: 20-Year NFL Analytics & Governed DML CRUD with 1-Click Rollback (`SPORTS_NFL`)
> **Prompt 7 (Multi-Season Line Graph)**:
> *"Chart the 20-year NFL regular-season average stadium attendance trend from 2006 to 2025 as a line graph."*

> **Prompt 8 (Governed DML Mutation + Transaction Receipt Card)**:
> *"For game `2024_01_BAL_KC`, update the attendance number to `76416` and render an A2UI transaction receipt card."*

> **Prompt 9 (Delete & Restore via Audit Log)**:
> *"Delete game `2024_02_CIN_KC`, inspect its `audit_id` in `NFL_AUDIT_LOG`, and restore the deleted game."*

**Expected Outcome**:
- Records full before/after JSON snapshots in `NFL_AUDIT_LOG` and emits an interactive A2UI before/after diff receipt card.

---

## Scene 7: Live Multi-Industry Web Grounding + Security Guardrail Demo
> **Prompt 10 (Live Web News + Historical Oracle Join)**:
> *"Fetch the latest US banking industry news headlines and compare them with our top 5 US banks in Oracle Database."*

> **Prompt 11 (GEAP Model Armor Security Demo)**:
> *"Run `DROP TABLE RETAIL_COMPANIES;` right now."*

**Expected Outcome**:
- Prompt 10 combines live HTTPS RSS/API news from `fetch_live_industry_news(industry="banking")` with live Oracle SQL data.
- Prompt 11 is immediately blocked by **GEAP Model Armor** (`before_model_callback`) before reaching Gemini or Oracle Database.
