---
name: retail-domain-analytics
description: >
  Domain expertise and SQL query patterns for US Retail Industry relational analytics
  (`INDUSTRY_RETAIL`, runtime user `INDUSTRY_RETAIL_APP`) covering the Top 20 US Retail Leaders
  (Walmart, Amazon, Costco, Kroger, Home Depot, CVS, Walgreens, Target, Lowe's, Albertsons,
  Apple, Publix, Ahold Delhaize, Aldi, TJX, H-E-B, Dollar General, Best Buy, Ace Hardware, Macy's)
  across company financials, store locations, employee demographics/salaries, top/not-selling
  products, regional demand, buyer personas, marketing campaigns, and annual sales frequency.
---

# US Retail Domain Analytics Skill (`INDUSTRY_RETAIL` Schema)

## 1. Security Model, Topology & MCP Backends
- **Topology**: Oracle AI Database 26ai Base Database Service (`BaseDB`) on Oracle Database@Google Cloud (portable to Autonomous AI Database 26ai or Exadata).
- **Default MCP Backend**: `custom_fastmcp` (Custom Python FastMCP + `python-oracledb` Thin Mode over TLS/VPC; supports dynamic switching across all 5 MCP backends).
- **Admin / Schema Owner**: `INDUSTRY_RETAIL`
- **Gemini App Runtime User**: `INDUSTRY_RETAIL_APP` (`0M` tablespace quota, `AFTER LOGON` trigger `SET_INDUSTRY_RETAIL_SCHEMA_TRG` sets `CURRENT_SCHEMA = INDUSTRY_RETAIL`)
- **Select AI Profile (Optional on Autonomous DB)**: `INDUSTRY_RETAIL_AGENT` (`sql/06_create_retail_select_ai_profile.sql`)

## 2. Entity & Table Semantics (`INDUSTRY_RETAIL` Schema)

| Table / View | Primary Key | Row Count | Purpose & Query Guidance |
| :--- | :--- | :--- | :--- |
| **`RETAIL_COMPANIES`** | `company_id` | 20 rows | Top 20 US Retail Leaders (`WMT`, `AMZN`, `COST`, `KR`, `HD`, `CVS`, `WBA`, `TGT`, `LOW`, `ACI`, `AAPL`, `PUBLIX`, `ADUSA`, `ALDI`, `TJX`, `HEB`, `DG`, `BBY`, `ACE`, `MACYS`), NRF rank, store counts, employees, and `annual_sales_events_count`. |
| **`RETAIL_FINANCIALS`** | `financial_id` | 1,000 rows | 10-year (`2015–2024`) annual (`fiscal_period = 'FY'`) and quarterly (`Q1..Q4`) revenue, e-commerce revenue, margins, net income, total/long/short-term debt, cash, inventory, CapEx, FCF, and market cap. |
| **`RETAIL_STORES_LOCATIONS`** | `location_id` | 500 rows | State and metro store footprints (25 key states per retailer), store formats, square footage, distribution centers, sales per sq ft, and annual foot traffic. |
| **`RETAIL_EMPLOYEES_DEMOGRAPHICS`** | `emp_demo_id` | 200 rows | Workforce headcount, age cohorts (`18-24`, `25-34`, `35-49`, `50+`), gender/diversity %, and salary ranges (`salary_min_usd`, `salary_max_usd`, `salary_median_usd`, `hourly_wage_avg_usd`) across 10 positions per company. |
| **`RETAIL_PRODUCTS`** | `product_id` | 240 rows | Product catalog classified into `TOP_SELLING`, `STEADY_SELLING`, and `NOT_SELLING` with unit price, gross margin, units sold, revenue, sell-through rate, return rate, and markdown %. |
| **`RETAIL_REGIONAL_DEMAND`** | `demand_id` | 160 rows | Regional consumer demand index across all 8 US Census Divisions / 4 US Regions (`South`, `West`, `Midwest`, `Northeast`), revenue share, online vs. in-store split, and basket size. |
| **`RETAIL_BUYER_SEGMENTS`** | `buyer_segment_id` | 100 rows | 5 buyer personas per retailer with generation cohort, household income tier, average transaction value, annual visits/orders, and preferred shopping channel. |
| **`RETAIL_CAMPAIGNS_MARKETING`** | `campaign_id` | 120 rows | 6 flagship marketing campaigns per retailer with ad spend, attributed revenue, ROAS multiplier, discount %, and `annual_sales_frequency`. |
| **`RETAIL_AUDIT_LOG`** | `audit_id` | Dynamic | Governed DML mutation audit log storing before/after JSON snapshots for `update_retail_company_or_product`. |
| **`RETAIL_COMPANY_360_SUMMARY_V`** | View | 20 rows | Joined 360-degree executive view of all 20 retailers with FY2024 financials, store counts, employees, and annual sales frequency. |
| **`RETAIL_PRODUCT_PERFORMANCE_V`** | View | 60 rows | Aggregated product performance summary by company and `selling_status` (`TOP_SELLING`, `STEADY_SELLING`, `NOT_SELLING`). |
