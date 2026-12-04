---
name: healthcare-domain-analytics
description: >
  Domain expertise and SQL query patterns for US Healthcare Industry relational analytics
  (`INDUSTRY_HEALTHCARE`, runtime user `INDUSTRY_HEALTHCARE_APP`) hosted on Oracle Database 19c
  on Google Compute Engine (GCE) via Cloud Run Direct VPC Egress (`mcp_toolbox_cloud_run` and
  `oracle_db_mcp_java_toolkit`). Covers the Top 25 US Healthcare Systems & Integrated Delivery
  Networks across financials, hospitals/clinics/staff footprint, employee demographics/salaries,
  top/not-selling clinical services & surgical operations, regional patient demand, buyers/payers/
  commercial units, and marketing campaigns & annual conferences.
---

# US Healthcare Domain Analytics Skill (`INDUSTRY_HEALTHCARE` Schema)

## 1. Security Model, Topology & MCP Backends
- **Topology**: Self-Managed Oracle Database 19c Enterprise Edition on Google Compute Engine (GCE) inside a private VPC (also portable to Oracle Autonomous AI Database 26ai or Oracle Base Database 26ai).
- **Default MCP Backends**:
  - **Curated Analytics**: `mcp_toolbox_cloud_run` (Google Cloud MCP Toolbox for Databases over HTTPS + Cloud Run Direct VPC Egress).
  - **Ad-Hoc SQL**: `oracle_db_mcp_java_toolkit` (`read-query`, `db-ping`, `explain-plan` over HTTPS TLS + Bearer token via Cloud Run VPC Egress; `oracle_sqlcl_mcp` available as optional demo toggle).
- **Admin / Schema Owner**: `INDUSTRY_HEALTHCARE`
- **Gemini App Runtime User**: `INDUSTRY_HEALTHCARE_APP` (`0M` tablespace quota, `AFTER LOGON` trigger `SET_INDUSTRY_HEALTHCARE_SCHEMA_TRG` sets `CURRENT_SCHEMA = INDUSTRY_HEALTHCARE`)
- **Optional Select AI Profile (Autonomous DB)**: `INDUSTRY_HEALTHCARE_AGENT` (`sql/12_create_healthcare_select_ai_profile.sql`)

## 2. Entity & Table Semantics (`INDUSTRY_HEALTHCARE` Schema)

| Table / View | Primary Key | Row Count | Purpose & Query Guidance |
| :--- | :--- | :--- | :--- |
| **`HEALTHCARE_ORGANIZATIONS`** | `org_id` | 25 rows | Top 25 US Healthcare Systems & Integrated Delivery Networks (`UHG`, `HCA`, `KP`, `CMN`, `ASC`, `PROV`, `UPMC`, `ADV`, `MAYO`, `CLEV`, `THC`, `UHS`, `TRIN`, `SUTT`, `MGB`, `BSWH`, `NYP`, `CORE`, `INTM`, `BSMH`, `BJC`, `PENN`, `NMH`, `CED`, `SHC`), sector, total hospitals/clinics/beds, doctors/nurses/employees, and annual conferences. |
| **`HEALTHCARE_FINANCIALS`** | `financial_id` | 1,250 rows | 10-year (`2015–2024`) annual (`fiscal_period = 'FY'`) and quarterly (`Q1..Q4`) revenue, patient service revenue, EBITDA, operating margin, net income, charity care, debt, cash, CapEx, and FCF. |
| **`HEALTHCARE_FACILITIES_LOCATIONS`** | `location_id` | 300 rows | State and metro facility footprints (hospitals, outpatient clinics, ambulatory surgery centers, licensed beds, doctors, nurses, annual admissions, and occupancy rates). |
| **`HEALTHCARE_EMPLOYEES_DEMOGRAPHICS`** | `emp_demo_id` | 250 rows | Clinical and administrative headcount across 10 roles per system, age cohorts, diversity %, and compensation (`salary_min_usd`, `salary_max_usd`, `salary_median_usd`). |
| **`HEALTHCARE_SERVICES_OPERATIONS`** | `service_id` | 300 rows | Clinical services & surgical operations classified into `TOP_SELLING`, `STEADY_SELLING`, and `NOT_SELLING` with annual revenue, case volume, margin, and reimbursement metrics. |
| **`HEALTHCARE_REGIONAL_DEMAND`** | `demand_id` | 200 rows | Regional patient and surgical demand index across US Regions (`South`, `West`, `Midwest`, `Northeast`), inpatient vs. outpatient vs. telehealth splits. |
| **`HEALTHCARE_BUYERS_PATIENTS_COMMERCIAL`** | `buyer_segment_id` | 125 rows | Payer mix, patient cohorts, and commercial units (Medicare, Medicaid, Commercial Payers, Self-Pay, Employer Direct Contracts) with share of revenue and visit frequency. |
| **`HEALTHCARE_CAMPAIGNS_CONFERENCES`** | `campaign_id` | 150 rows | Marketing campaigns and annual clinical conferences with spend, attributed revenue, ROI, CME credits, and attendance. |
| **`HEALTHCARE_AUDIT_LOG`** | `audit_id` | Dynamic | Governed DML mutation audit log storing before/after JSON snapshots for `update_healthcare_organization_or_service`. |
| **`HEALTHCARE_ORG_360_SUMMARY_V`** | View | 25 rows | Joined 360-degree executive view of all 25 healthcare systems with FY2024 financials, hospital/clinic footprints, and clinical staffing. |
| **`HEALTHCARE_SERVICE_PERFORMANCE_V`** | View | 75 rows | Aggregated clinical service performance by organization and `selling_status` (`TOP_SELLING`, `STEADY_SELLING`, `NOT_SELLING`). |

## 3. Curated Analytics Categories (`query_healthcare_analytics_summary` / `generate_healthcare_category_chart_a2ui`)
1. `organization_financials_ranking` — Revenue, operating margin, EBITDA, and net income rankings (`FISCAL_PERIOD = 'FY'`).
2. `facilities_hospitals_clinics_staff` — Hospital, clinic, bed, doctor, and nurse counts by state/region.
3. `employee_demographics_and_salaries` — Clinical and administrative role headcount and median compensation.
4. `top_and_not_selling_services_operations` — Service line revenue and growth status (`TOP_SELLING`, `STEADY_SELLING`, `NOT_SELLING`).
5. `regional_demand_hotspots` — Regional patient demand index and care-setting splits.
6. `buyers_patients_and_commercial_units` — Revenue share across payers, patient cohorts, and commercial units.
7. `campaigns_and_annual_conferences` — Clinical conference attendance, campaign spend, and attributed revenue.
