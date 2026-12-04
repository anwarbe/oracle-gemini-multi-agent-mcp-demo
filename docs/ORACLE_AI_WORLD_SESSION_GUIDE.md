# Conference & AI Camp Session Guide & Technical Explainer (10–15 Min Talk Track)

**Session Title**: *From Natural Language to Interactive Dashboards: Orchestrating Multi-Agent AI Across Gemini Enterprise & Oracle AI Database*

![Oracle AI Database & Gemini Enterprise Multi-Agent Control Plane Architecture](images/architecture_diagram.jpg)

---

## 1. The 30-Second Elevator Pitch (Multi-Industry Use Case)

> *"Imagine a Retail VP, a Chief Banking Risk Officer, a Healthcare Network CIO, or a Sports Analytics Director sitting in a meeting. They want to rank top performers across live Oracle databases, visualize percentage shares in interactive charts, combine historical database metrics with today's breaking web news, and even perform an audited data update with 1-click undo—all in plain English.*
>
> *Normally, that takes a BI dashboard team, a SQL analyst, a web researcher, and a DBA. Today, we do all of it in seconds inside one chat window by combining **Google Cloud Gemini Enterprise (ADK 2.0 + A2UI)** with **Oracle Database on Google Cloud** across Autonomous AI Database, BaseDB, and Oracle on GCE."*

---

## 2. Plain-English Glossary: The 5 Core Building Blocks

When speaking to a mixed audience of executives, architects, and DBAs, use these one-sentence analogies before diving into the diagram:

| Technical Term | Simple Stage Analogy | Plain-English Explanation |
| :--- | :--- | :--- |
| **Multi-Agent Orchestration (`ADK 2.0`)** | **"The Head Coach & Specialist Coaches"** | Instead of one giant AI prompt trying to do everything, one **Root Coordinator Agent** listens to your question and routes it to the right specialist sub-agent (A2A, Universal MCP, A2UI Charts, or Live Web). |
| **A2A (`Agent-to-Agent Protocol`)** | **"A Standard Phone Line Between Google & Oracle Agents"** | Oracle publishes an official **Oracle AI Database Agent** on Google Cloud Marketplace. Instead of reinventing it, Google's coordinator talks to Oracle's agent via **A2A v0.3.0** + **OAuth 2.0**. |
| **MCP (`Model Context Protocol`)** | **"The Universal USB-C Cable for Databases"** | Instead of custom glue code per database, **MCP** lets our agent plug into **any** Oracle database (`19c`, `21c`, `23ai`, `26ai`) using 5 live backends: **Google Cloud Managed Oracle MCP**, **Oracle ORDS HTTPS MCP**, **Google Cloud MCP Toolbox**, **Custom Python FastMCP**, and the **Oracle DB MCP Java Toolkit**. |
| **A2UI (`Agent-to-User Interface`)** | **"Turning Chat Replies into Live Dashboards"** | Executives don't want a wall of text when they ask for numbers. **A2UI** emits live interactive bar/pie/donut/line/scatter charts, 4-card KPI ribbons, sortable tables, and "Before & After" change receipts right inside the chat. |
| **Oracle AI Database on Google Cloud** | **"Bringing AI to the Data, Not Data to the AI"** | All operational records across **Retail (`BaseDB 26ai`)**, **Banking (`Autonomous DB 26ai`)**, **Healthcare (`Oracle 19c on GCE`)**, and **Sports/NFL (`Autonomous DB 26ai`)** stay governed inside Oracle while AI queries them safely in place. |

---

## 3. Time-Boxed 12-Minute Walkthrough of the Architecture

Walk the audience **Left → Center → Right** across the three columns of the diagram.

### Minute 0:00 – 2:00 | The Problem & Multi-Industry Showcase
* **What to say**:
  * "Most enterprise AI demos stop at a simple chatbot over PDFs. Real enterprises run on structured operational data in **Oracle Databases**—often split across Autonomous DB, BaseDB, Exadata, and GCE/On-Premises—and business users need three things simple chatbots fail at:
    1. **Trustworthy numbers** from live relational tables—plus live context from the web.
    2. **Visual answers**—interactive charts, KPI cards, and sortable tables, not paragraphs.
    3. **Safe actions**—the ability to update a record with strict least-privilege security and automatic audit snapshots."
  * "To prove this isn't a toy single-table demo, our live platform spans **4 real-world industries** across **3 Oracle topologies** and **5 MCP mechanisms**:
    * **US Retail (`INDUSTRY_RETAIL`)** on **Oracle BaseDB 26ai** via **Custom FastMCP**
    * **US Banking (`INDUSTRY_BANKING`)** on **Oracle Autonomous AI DB 26ai** via **Oracle ORDS HTTPS MCP**
    * **US Healthcare (`INDUSTRY_HEALTHCARE`)** on **Oracle 19c on GCE** via **Cloud Run MCP Toolbox** + **Oracle DB MCP Java Toolkit**
    * **20-Year NFL Sports (`SPORTS_NFL`)** on **Oracle Autonomous AI DB 26ai** via **Google Cloud Managed Oracle MCP**"

---

### Minute 2:00 – 5:00 | Left Column: Interface & AI Experience Layer (`Gemini Enterprise`, `A2UI`, & `OAuth 2.0`)
* **One Front Door (`Gemini Enterprise`)**: The analyst asks a plain-English question across any industry—or compares all 4 industries in a single prompt.
* **Rich Visuals with `A2UI`**: Instead of hallucinating broken image URLs, the agent emits structured `<a2a_datapart_json>` UI surfaces rendered natively at the top of the chat:
  * **Co-Branded Header**: Oracle + Google Cloud + Gemini Enterprise branding.
  * **4-Card KPI Summary Ribbon**: Instant executive highlights (*Top Leader*, *Total*, *Average*, and dynamic *Live Data Engine* provenance showing BaseDB, Autonomous DB, or Oracle on GCE + active MCP backend).
  * **Interactive Charts (`VegaChart`)**: Bar, horizontal bar, grouped bar, pie/donut, line, area, and scatter plots.
  * **Ranked Breakdown & Sortable `DataGrid` / `RichTable`**.
* **Per-User OAuth 2.0 Identity**: Users sign in via OAuth 2.0 PKCE so the database enforces their exact least-privilege role (`*_APP`).

---

### Minute 5:00 – 8:30 | Center Column: Google Cloud Multi-Agent & 5-MCP Orchestration Layer
* **ADK 2.0 Coordinator Pattern**: Deployed on **Vertex AI Agent Engine** with two security/UX callbacks:
  * **`before_model_callback` (GEAP Model Armor)**: Screens every user prompt for destructive DDL (`DROP`/`TRUNCATE`/`ALTER`), Oracle network exfiltration packages (`UTL_HTTP`/`DBMS_LDAP`), and prompt injections before it ever reaches Gemini.
  * **`after_model_callback` (A2UI Pinning & Sanitization)**: Prepends interactive A2UI surfaces to the top of the response and strips any internal database account names (`*_APP`).
* **4 Specialist Sub-Agents**:
  1. **A2A Sub-Agent**: Bridges to Oracle's immutable Marketplace Agent for Select AI NL2SQL.
  2. **A2UI Visualization Sub-Agent**: Turns live Oracle SQL rows into interactive charts, KPI ribbons, and DML audit receipt cards across all industries and custom schemas.
  3. **Universal Oracle MCP Sub-Agent**: Executes validated read-only SQL and audited DML writes across all 5 pluggable MCP mechanisms.
  4. **Multi-Industry Live Web Grounding Sub-Agent**: Fetches live HTTPS news feeds for Retail, Banking, Healthcare, and Sports/NFL to pair with historical database metrics.

---

### Minute 8:30 – 11:30 | Right Column: Data Execution Layer & Deep Data Security
* **Zero Public SQL*Net Exposure**:
  * Banking queries flow over **HTTPS Port 443** via **Oracle ORDS** (L7 Cloud Armor WAF inspectable).
  * Healthcare queries on private-VPC GCE instances flow through **Cloud Run Direct VPC Egress** (IAM OIDC authenticated + TLS/Bearer for the Java MCP Toolkit).
* **Dual-Account Least-Privilege Separation + Automatic Audit Snapshots**:
  * Every schema separates the **Schema Owner** (DDL owner) from the **`*_APP` Data Worker** (`0M` quota, zero DDL permissions).
  * Every allowed DML mutation captures a full `BEFORE` and `AFTER` JSON snapshot in `*_AUDIT_LOG` and emits an interactive A2UI Transaction Receipt Card.
* **Any Oracle Database, Any Version, Any Schema**:
  * Adding your own enterprise schema requires only a YAML profile in `config/database_config.yaml` and a least-privilege `*_APP` account — zero agent code changes.

---

## 4. Likely Audience Questions & Crisp Answers (Q&A Prep)

* **Q1: "Does this only work with Oracle 26ai Autonomous Database?"**
  * **Answer**: *"No! In our live matrix, Retail runs on Oracle BaseDB 26ai, Banking and NFL run on Autonomous AI Database 26ai, and Healthcare runs on self-managed Oracle 19c on GCE. Through our 5 pluggable MCP backends, the exact same Gemini Enterprise agent works across Oracle `19c`, `21c`, `23ai`, and `26ai` on ADB, BaseDB, Exadata, GCE, or on-premises."*
* **Q2: "How do you prevent an AI agent from dropping or corrupting production tables?"**
  * **Answer**: *"Defense in depth across 4 layers: (1) **GEAP Model Armor** blocks destructive prompts before they reach the LLM; (2) our MCP server's **read-only SQL validator** rejects DDL, DML, stacked statements, and dangerous Oracle packages on every analytical endpoint; (3) the runtime account (`*_APP`) physically lacks DDL privileges and has `0M` tablespace quota in Oracle; and (4) governed DML tools log full JSON before/after snapshots to `*_AUDIT_LOG`."*
* **Q3: "What is the difference between MCP and A2A in this architecture?"**
  * **Answer**: *"Think of **A2A (Agent-to-Agent)** as two autonomous agents collaborating—our Google Coordinator delegating NL2SQL to Oracle's Marketplace Agent. Think of **MCP (Model Context Protocol)** as a standardized tool interface plugging our agent directly into database queries, benchmarks, and governed transactions. Combining both gives you official Oracle Select AI plus full multi-topology and visualization control."*
* **Q4: "How do I adapt this repo to my company's Oracle schema?"**
  * **Answer**: *"Copy `.env.example` to `.env`, add your Oracle connection profile in `config/database_config.yaml`, and call the built-in universal tools (`list_industry_schema_tables_and_counts`, `execute_read_only_industry_sql`, and `generate_custom_sql_chart_a2ui`) with your schema name—no code changes required."*
