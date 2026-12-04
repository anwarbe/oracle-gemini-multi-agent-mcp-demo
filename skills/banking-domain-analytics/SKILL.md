---
name: banking-domain-analytics
description: >
  Domain expertise and SQL query patterns for US Banking Industry relational analytics
  (`INDUSTRY_BANKING`, runtime user `INDUSTRY_BANKING_APP`) covering the Top 50 Banks in the
  United States across history/milestones, founders, multi-year financials, city/metro branch
  locations, employees and average salaries, banking products/services, and client segments.
---

# US Banking Domain Analytics Skill (`INDUSTRY_BANKING` Schema)

## 1. Security Model, Topology & MCP Backends
- **Topology**: Oracle Autonomous AI Database 26ai (`ADB`) on Oracle Database@Google Cloud.
- **Default MCP Backend**: `oracle_ords_mcp` (Oracle ORDS HTTPS REST-Enabled SQL MCP over Port `443` — L7 Cloud Armor WAF inspectable with zero SQL*Net `1521` port exposure).
- **Admin / Schema Owner**: `INDUSTRY_BANKING`
- **Gemini App Runtime User**: `INDUSTRY_BANKING_APP` (`0M` tablespace quota, `AFTER LOGON` trigger `SET_INDUSTRY_BANKING_SCHEMA_TRG` sets `CURRENT_SCHEMA = INDUSTRY_BANKING`)
- **Select AI Profile**: `INDUSTRY_BANKING_AGENT` (`sql/09_create_banking_select_ai_profile.sql`)

## 2. Entity & Table Semantics (`INDUSTRY_BANKING` Schema)

| Table / View | Primary Key | Row Count | Purpose & Query Guidance |
| :--- | :--- | :--- | :--- |
| **`BANKING_INSTITUTIONS`** | `bank_id` | 50 rows | Top 50 US Banks ranked `#1–#50` by consolidated assets (`JPM`, `BAC`, `C`, `WFC`, `GS`, `MS`, `USB`, `PNC`, `TFC`, `COF`, etc.), `founded_year`, `founders`, `hq_city`, `hq_state`, `total_assets_usd_billions`, `total_deposits_usd_billions`, `total_loans_usd_billions`, `us_branch_count`, `total_employees`, `avg_employee_salary_usd`, and `brief_history`. |
| **`BANKING_HISTORY_MILESTONES`** | `milestone_id` | 150 rows | Historical milestones (`FOUNDING`, `MERGER_ACQUISITION`, `DIGITAL_AND_AI_TRANSFORMATION`) from `1784` to `2025`, documenting founders, predecessors, and M&A deals. |
| **`BANKING_FINANCIALS`** | `financial_id` | 550 rows | Multi-year (`2018–2024` `FY` and `2024` `Q1..Q4`) financial statements and regulatory ratios: assets, deposits, loans, total revenue, NII, non-interest income, net income, debt, equity, CET1 ratio, NIM, ROA, ROE, and efficiency ratio. |
| **`BANKING_LOCATIONS_CITIES`** | `location_id` | 300 rows | 6 major city/metro markets per bank with `branch_count_in_market`, `atm_count_in_market`, `local_deposits_usd_millions`, `deposit_market_share_pct`, and `local_employees_estimate`. |
| **`BANKING_EMPLOYEES_SALARIES`** | `emp_role_id` | 450 rows | 9 banking job roles per institution with headcount, demographics, `salary_min_usd`, `salary_max_usd`, `avg_base_salary_usd`, `avg_annual_bonus_usd`, and `total_comp_avg_usd`. |
| **`BANKING_PRODUCTS_SERVICES`** | `product_id` | 350 rows | 7 financial products and services per bank (`FLAGSHIP_LEADER`, `CORE_GROWING`, `LEGACY_NICHE`), APY/interest rates, fees, active accounts, portfolio balances, and revenue. |
| **`BANKING_CLIENT_SEGMENTS`** | `client_segment_id` | 250 rows | 5 client segments per bank (Consumer, Affluent, High-Net-Worth Private Bank, Small Business SMB, Commercial & Institutional) with relationship balances, digital adoption, and NPS. |
| **`BANKING_AUDIT_LOG`** | `audit_id` | Dynamic | Governed DML mutation audit log storing before/after JSON snapshots for `update_banking_institution_or_product`. |
| **`BANKING_INSTITUTION_360_V`** | View | 50 rows | Joined 360-degree view of all 50 US banks with founders, headquarters, assets, deposits, employees, average salary, and FY2024 financial ratios. |
| **`BANKING_PRODUCT_PORTFOLIO_V`** | View | 350 rows | Aggregated banking product portfolio view by bank, `service_line`, and `adoption_status`. |
