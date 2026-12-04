-- ============================================================================
-- 11_create_healthcare_schema.sql
-- Oracle Database Relational Schema for US Healthcare Industry Analytics (INDUSTRY_HEALTHCARE)
-- Deployed on Oracle Database 19c on Google Compute Engine (target PDB: PDB)
-- (Also portable to Oracle Autonomous AI Database 26ai or Oracle BaseDB 26ai)
-- Admin / Schema Owner: INDUSTRY_HEALTHCARE | Gemini App User: INDUSTRY_HEALTHCARE_APP
--
-- Covers the Top 25 US Healthcare Systems & Healthcare Organizations sourced from
-- public SEC 10-K/10-Q filings, CMS Hospital Cost Reports (HCRIS) & Care Compare,
-- IRS Form 990 & Audited Financial Statements, AHA Annual Survey, and BLS OEWS:
--   UnitedHealth Group (Optum), HCA Healthcare, CVS Health (Aetna/Oak Street),
--   Elevance Health (Carelon), The Cigna Group (Evernorth), Humana (CenterWell),
--   Centene Corporation, Kaiser Permanente, Tenet Healthcare (USPI),
--   Universal Health Services, Community Health Systems, CommonSpirit Health,
--   Ascension Health, Providence St. Joseph Health, Trinity Health, Advocate Health,
--   Mayo Clinic, Cleveland Clinic, UPMC, Sutter Health, Mass General Brigham,
--   NewYork-Presbyterian, Intermountain Health, Baylor Scott & White Health,
--   and Northwell Health.
--
-- Multi-Table Design:
--   1. HEALTHCARE_ORGANIZATIONS          (Master profile, hospitals, clinics, doctors, nurses, employees, annual conferences)
--   2. HEALTHCARE_FINANCIALS             (Multi-year & quarterly revenue, patient revenue, debt, EBITDA, margins, charity care, FCF)
--   3. HEALTHCARE_FACILITIES_LOCATIONS   (State/metro hospitals, clinics, surgery centers, beds, doctors, nurses, admissions, occupancy)
--   4. HEALTHCARE_EMPLOYEES_DEMOGRAPHICS (Workforce headcount, clinical/admin roles, age cohorts, demographics, salary ranges per position)
--   5. HEALTHCARE_SERVICES_OPERATIONS    (Top-selling, steady-selling, and not-selling clinical services & surgical operations)
--   6. HEALTHCARE_REGIONAL_DEMAND        (Regions with highest patient & surgical demand, inpatient/outpatient/telehealth splits)
--   7. HEALTHCARE_BUYERS_PATIENTS_COMMERCIAL (Types of buyers, payers, patient cohorts, and commercial units)
--   8. HEALTHCARE_CAMPAIGNS_CONFERENCES  (Marketing campaigns, annual conference frequency, attendance, CME credits, and ROI)
--   9. HEALTHCARE_AUDIT_LOG              (Governed DML mutation audit log with before/after JSON snapshots)
-- ============================================================================

-- 1. HEALTHCARE_ORGANIZATIONS (Top 25 US Healthcare Systems & Leaders Master Table)
BEGIN
    EXECUTE IMMEDIATE 'DROP TABLE HEALTHCARE_ORGANIZATIONS CASCADE CONSTRAINTS';
EXCEPTION
    WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF;
END;
/

CREATE TABLE HEALTHCARE_ORGANIZATIONS (
    org_id                      VARCHAR2(20)    PRIMARY KEY,
    us_revenue_rank             NUMBER(4)       NOT NULL,
    org_name                    VARCHAR2(140)   NOT NULL,
    ticker_or_ein               VARCHAR2(30)    NOT NULL,
    ownership_type              VARCHAR2(50)    NOT NULL,
    healthcare_sector           VARCHAR2(80)    NOT NULL,
    sub_sector                  VARCHAR2(120),
    founded_year                NUMBER(4)       NOT NULL,
    founders                    VARCHAR2(240),
    hq_city                     VARCHAR2(80)    NOT NULL,
    hq_state                    VARCHAR2(10)    NOT NULL,
    ceo_name                    VARCHAR2(120),
    total_hospitals             NUMBER(6)       DEFAULT 0,
    total_clinics               NUMBER(8)       DEFAULT 0,
    licensed_beds               NUMBER(8)       DEFAULT 0,
    total_doctors               NUMBER(8)       DEFAULT 0,
    total_nurses                NUMBER(8)       DEFAULT 0,
    total_employees             NUMBER(10)      DEFAULT 0,
    annual_conferences_count    NUMBER(5)       DEFAULT 0,
    cms_star_rating_avg         NUMBER(3,2)     DEFAULT 4.0,
    primary_brand_color         VARCHAR2(20),
    secondary_brand_color       VARCHAR2(20),
    organization_description    VARCHAR2(600),
    updated_at                  TIMESTAMP       DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_hc_org_rank ON HEALTHCARE_ORGANIZATIONS(us_revenue_rank);
CREATE INDEX idx_hc_org_state ON HEALTHCARE_ORGANIZATIONS(hq_state);

COMMENT ON TABLE HEALTHCARE_ORGANIZATIONS IS 'Master directory of the Top 25 US Healthcare Systems and Healthcare Organizations with counts of hospitals, ambulatory clinics, licensed beds, affiliated doctors, registered nurses, total employees, CMS star ratings, and number of annual conferences held.';
COMMENT ON COLUMN HEALTHCARE_ORGANIZATIONS.org_id IS 'Canonical healthcare organization code (e.g., UNH, HCA, CVS, ELV, CI, HUM, CNC, KP, THC, UHS, CYH, CSH, ASC, PROV, TRIN, ADV, MAYO, CLEV, UPMC, SUTTER, MGB, NYP, INTM, BSWH, NORTH).';
COMMENT ON COLUMN HEALTHCARE_ORGANIZATIONS.annual_conferences_count IS 'Total number of major medical, clinical, and healthcare industry conferences hosted or co-hosted annually.';

-- 2. HEALTHCARE_FINANCIALS (Company Financials, Revenue, Debt, EBITDA, Charity Care, Cash Flow)
BEGIN
    EXECUTE IMMEDIATE 'DROP TABLE HEALTHCARE_FINANCIALS CASCADE CONSTRAINTS';
EXCEPTION
    WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF;
END;
/

CREATE TABLE HEALTHCARE_FINANCIALS (
    financial_id                        NUMBER          PRIMARY KEY,
    org_id                              VARCHAR2(20)    NOT NULL,
    org_name                            VARCHAR2(140)   NOT NULL,
    fiscal_year                         NUMBER(4)       NOT NULL,
    fiscal_period                       VARCHAR2(10)    DEFAULT 'FY',
    revenue_usd_millions                NUMBER(14,2)    NOT NULL,
    patient_service_rev_millions        NUMBER(14,2),
    premium_and_capitation_millions     NUMBER(14,2),
    operating_income_usd_millions       NUMBER(14,2),
    ebitda_usd_millions                 NUMBER(14,2),
    net_income_usd_millions             NUMBER(14,2),
    total_debt_usd_millions             NUMBER(14,2),
    long_term_debt_usd_millions         NUMBER(14,2),
    short_term_debt_usd_millions        NUMBER(14,2),
    cash_and_equiv_usd_millions         NUMBER(14,2),
    total_assets_usd_millions           NUMBER(14,2),
    net_assets_or_equity_millions       NUMBER(14,2),
    debt_to_equity_ratio                NUMBER(8,2),
    operating_margin_pct                NUMBER(6,2),
    ebitda_margin_pct                   NUMBER(6,2),
    net_margin_pct                      NUMBER(6,2),
    charity_care_usd_millions           NUMBER(12,2),
    capex_usd_millions                  NUMBER(12,2),
    free_cash_flow_usd_millions         NUMBER(12,2),
    market_cap_usd_billions             NUMBER(10,2),
    updated_at                          TIMESTAMP       DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_hc_fin_org_yr ON HEALTHCARE_FINANCIALS(org_id, fiscal_year, fiscal_period);

COMMENT ON TABLE HEALTHCARE_FINANCIALS IS 'Historical financial performance (2017-2025 annual FY and quarterly Q1-Q4 reports) for the 25 healthcare organizations including total revenue, net patient service revenue, premium/capitation revenue, EBITDA, net income, total debt, long-term debt, cash, assets, equity, charity care/community benefit, CapEx, and free cash flow.';
COMMENT ON COLUMN HEALTHCARE_FINANCIALS.fiscal_period IS 'FY for full fiscal year summary, or Q1, Q2, Q3, Q4 for quarterly reporting.';
COMMENT ON COLUMN HEALTHCARE_FINANCIALS.total_debt_usd_millions IS 'Total short-term and long-term debt obligations in millions of USD.';

-- 3. HEALTHCARE_FACILITIES_LOCATIONS (Hospitals, Clinics, Doctors, Nurses, Locations & Operational Data)
BEGIN
    EXECUTE IMMEDIATE 'DROP TABLE HEALTHCARE_FACILITIES_LOCATIONS CASCADE CONSTRAINTS';
EXCEPTION
    WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF;
END;
/

CREATE TABLE HEALTHCARE_FACILITIES_LOCATIONS (
    location_id                         NUMBER          PRIMARY KEY,
    org_id                              VARCHAR2(20)    NOT NULL,
    org_name                            VARCHAR2(140)   NOT NULL,
    state_code                          VARCHAR2(10)    NOT NULL,
    state_name                          VARCHAR2(60)    NOT NULL,
    us_region                           VARCHAR2(30)    NOT NULL,
    primary_metro_area                  VARCHAR2(100)   NOT NULL,
    facility_network_type               VARCHAR2(100)   NOT NULL,
    hospitals_count                     NUMBER(6)       NOT NULL,
    clinics_count                       NUMBER(7)       NOT NULL,
    ambulatory_surgery_centers          NUMBER(6)       DEFAULT 0,
    licensed_beds_in_market             NUMBER(8)       DEFAULT 0,
    icu_beds_in_market                  NUMBER(7)       DEFAULT 0,
    doctors_count                       NUMBER(8)       NOT NULL,
    nurses_count                        NUMBER(8)       NOT NULL,
    nurse_to_patient_ratio              NUMBER(5,2),
    annual_inpatient_admissions         NUMBER(10)      DEFAULT 0,
    annual_outpatient_visits            NUMBER(12)      DEFAULT 0,
    er_visits_thousands                 NUMBER(10,2)    DEFAULT 0,
    avg_length_of_stay_days             NUMBER(5,2),
    bed_occupancy_pct                   NUMBER(5,2),
    trauma_center_level                 VARCHAR2(30),
    telehealth_enabled                  VARCHAR2(10)    DEFAULT 'YES',
    updated_at                          TIMESTAMP       DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_hc_loc_org_state ON HEALTHCARE_FACILITIES_LOCATIONS(org_id, state_code);
CREATE INDEX idx_hc_loc_region ON HEALTHCARE_FACILITIES_LOCATIONS(us_region);

COMMENT ON TABLE HEALTHCARE_FACILITIES_LOCATIONS IS 'State-by-state and metro-level healthcare facility footprints detailing number of hospitals, outpatient clinics, ambulatory surgery centers, licensed beds, ICU beds, doctors, registered nurses, inpatient admissions, outpatient visits, ER volume, average length of stay, and bed occupancy rates.';

-- 4. HEALTHCARE_EMPLOYEES_DEMOGRAPHICS (Employees, Roles, Ages, Demographics, Salary Ranges per Position)
BEGIN
    EXECUTE IMMEDIATE 'DROP TABLE HEALTHCARE_EMPLOYEES_DEMOGRAPHICS CASCADE CONSTRAINTS';
EXCEPTION
    WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF;
END;
/

CREATE TABLE HEALTHCARE_EMPLOYEES_DEMOGRAPHICS (
    emp_demo_id                         NUMBER          PRIMARY KEY,
    org_id                              VARCHAR2(20)    NOT NULL,
    org_name                            VARCHAR2(140)   NOT NULL,
    position_title                      VARCHAR2(120)   NOT NULL,
    role_category                       VARCHAR2(60)    NOT NULL,
    department                          VARCHAR2(80)    NOT NULL,
    credential_required                 VARCHAR2(60)    NOT NULL,
    headcount_estimate                  NUMBER(10)      NOT NULL,
    pct_of_org_workforce                NUMBER(6,2),
    avg_age                             NUMBER(4,1),
    age_range_20_29_pct                 NUMBER(5,2),
    age_range_30_39_pct                 NUMBER(5,2),
    age_range_40_54_pct                 NUMBER(5,2),
    age_range_55_plus_pct               NUMBER(5,2),
    female_pct                          NUMBER(5,2),
    male_pct                            NUMBER(5,2),
    diverse_representation_pct          NUMBER(5,2),
    salary_min_usd                      NUMBER(10,2)    NOT NULL,
    salary_max_usd                      NUMBER(10,2)    NOT NULL,
    salary_median_usd                   NUMBER(10,2)    NOT NULL,
    hourly_wage_avg_usd                 NUMBER(8,2),
    sign_on_bonus_avg_usd               NUMBER(10,2)    DEFAULT 0,
    annual_turnover_pct                 NUMBER(5,2),
    avg_tenure_years                    NUMBER(5,2),
    updated_at                          TIMESTAMP       DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_hc_emp_org_cat ON HEALTHCARE_EMPLOYEES_DEMOGRAPHICS(org_id, role_category);

COMMENT ON TABLE HEALTHCARE_EMPLOYEES_DEMOGRAPHICS IS 'Healthcare workforce demographics, headcount, roles, credentials (MD/DO, RN/BSN, NP, PA-C, PharmD, MHA), age cohort distributions (20-29, 30-39, 40-54, 55+), gender/diversity percentages, and salary ranges (min, max, median, hourly wage, sign-on bonus) per position.';

-- 5. HEALTHCARE_SERVICES_OPERATIONS (Top-Selling, Steady-Selling, and Not-Selling Services & Surgical Operations)
BEGIN
    EXECUTE IMMEDIATE 'DROP TABLE HEALTHCARE_SERVICES_OPERATIONS CASCADE CONSTRAINTS';
EXCEPTION
    WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF;
END;
/

CREATE TABLE HEALTHCARE_SERVICES_OPERATIONS (
    service_id                          NUMBER          PRIMARY KEY,
    org_id                              VARCHAR2(20)    NOT NULL,
    org_name                            VARCHAR2(140)   NOT NULL,
    service_code                        VARCHAR2(40)    NOT NULL,
    service_name                        VARCHAR2(180)   NOT NULL,
    clinical_service_line               VARCHAR2(80)    NOT NULL,
    operation_type                      VARCHAR2(80)    NOT NULL,
    care_setting                        VARCHAR2(50)    NOT NULL,
    selling_status                      VARCHAR2(30)    NOT NULL,
    avg_reimbursement_usd               NUMBER(12,2)    NOT NULL,
    operating_margin_pct                NUMBER(6,2),
    annual_procedure_volume             NUMBER(12)      NOT NULL,
    annual_revenue_usd_millions         NUMBER(12,2)    NOT NULL,
    or_or_unit_utilization_pct          NUMBER(6,2),
    readmission_rate_pct                NUMBER(5,2),
    hcahps_satisfaction_pct             NUMBER(5,2),
    top_demand_region                   VARCHAR2(30),
    primary_buyer_type                  VARCHAR2(80),
    updated_at                          TIMESTAMP       DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_hc_srv_org_status ON HEALTHCARE_SERVICES_OPERATIONS(org_id, selling_status);
CREATE INDEX idx_hc_srv_line ON HEALTHCARE_SERVICES_OPERATIONS(clinical_service_line);

COMMENT ON TABLE HEALTHCARE_SERVICES_OPERATIONS IS 'Clinical services, surgical operations, diagnostic imaging, and specialty care programs categorized into TOP_SELLING (high-demand/high-margin growth lines), STEADY_SELLING (core clinical operations), and NOT_SELLING (underutilized/low-reimbursement/phasing-out services).';
COMMENT ON COLUMN HEALTHCARE_SERVICES_OPERATIONS.selling_status IS 'Service demand & commercial velocity classification: TOP_SELLING, STEADY_SELLING, or NOT_SELLING.';

-- 6. HEALTHCARE_REGIONAL_DEMAND (Regions with the Most Demand, Inpatient vs Outpatient vs Telehealth)
BEGIN
    EXECUTE IMMEDIATE 'DROP TABLE HEALTHCARE_REGIONAL_DEMAND CASCADE CONSTRAINTS';
EXCEPTION
    WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF;
END;
/

CREATE TABLE HEALTHCARE_REGIONAL_DEMAND (
    demand_id                           NUMBER          PRIMARY KEY,
    org_id                              VARCHAR2(20)    NOT NULL,
    org_name                            VARCHAR2(140)   NOT NULL,
    us_region                           VARCHAR2(30)    NOT NULL,
    census_division                     VARCHAR2(50)    NOT NULL,
    top_metro_market                    VARCHAR2(100)   NOT NULL,
    fiscal_year                         NUMBER(4)       NOT NULL,
    quarter                             VARCHAR2(10)    NOT NULL,
    demand_index_score                  NUMBER(6,2)     NOT NULL,
    demand_rank                         NUMBER(3)       NOT NULL,
    regional_revenue_share_pct          NUMBER(6,2),
    regional_revenue_usd_millions       NUMBER(12,2),
    yoy_volume_growth_pct               NUMBER(6,2),
    inpatient_share_pct                 NUMBER(6,2),
    outpatient_share_pct                NUMBER(6,2),
    telehealth_share_pct                NUMBER(6,2),
    top_demanded_service_line           VARCHAR2(80),
    slowest_service_line                VARCHAR2(80),
    population_65_plus_pct              NUMBER(5,2),
    avg_appointment_wait_days           NUMBER(5,1),
    covered_lives_millions              NUMBER(8,2),
    updated_at                          TIMESTAMP       DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_hc_dem_org_reg ON HEALTHCARE_REGIONAL_DEMAND(org_id, us_region, fiscal_year);

COMMENT ON TABLE HEALTHCARE_REGIONAL_DEMAND IS 'Regional healthcare demand analytics across US Regions (South, West, Midwest, Northeast) and Census Divisions, ranking where patient & surgical demand is highest, regional revenue share, inpatient vs. outpatient vs. telehealth splits, senior population share, and appointment wait times.';

-- 7. HEALTHCARE_BUYERS_PATIENTS_COMMERCIAL (Types of Buyers, Patients, Payers & Commercial Units)
BEGIN
    EXECUTE IMMEDIATE 'DROP TABLE HEALTHCARE_BUYERS_PATIENTS_COMMERCIAL CASCADE CONSTRAINTS';
EXCEPTION
    WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF;
END;
/

CREATE TABLE HEALTHCARE_BUYERS_PATIENTS_COMMERCIAL (
    buyer_segment_id                    NUMBER          PRIMARY KEY,
    org_id                              VARCHAR2(20)    NOT NULL,
    org_name                            VARCHAR2(140)   NOT NULL,
    buyer_or_patient_name               VARCHAR2(120)   NOT NULL,
    segment_category                    VARCHAR2(60)    NOT NULL,
    age_or_employer_cohort              VARCHAR2(60)    NOT NULL,
    coverage_or_contract_tier           VARCHAR2(80)    NOT NULL,
    covered_lives_or_patients_k         NUMBER(12,2)    NOT NULL,
    share_of_volume_pct                 NUMBER(6,2)     NOT NULL,
    share_of_revenue_pct                NUMBER(6,2)     NOT NULL,
    avg_episode_reimbursement_usd       NUMBER(10,2)    NOT NULL,
    annual_visits_per_patient           NUMBER(6,1)     NOT NULL,
    annual_spend_per_patient_usd        NUMBER(10,2)    NOT NULL,
    chronic_care_prevalence_pct         NUMBER(5,2),
    digital_portal_active_pct           NUMBER(5,2),
    collection_rate_pct                 NUMBER(5,2),
    net_promoter_score                  NUMBER(5,1),
    updated_at                          TIMESTAMP       DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_hc_buy_org_seg ON HEALTHCARE_BUYERS_PATIENTS_COMMERCIAL(org_id, segment_category);

COMMENT ON TABLE HEALTHCARE_BUYERS_PATIENTS_COMMERCIAL IS 'Breakdown of healthcare buyers, payer categories, patient cohorts, and commercial units (Commercial Employer Health Plans, Medicare Advantage, Traditional Medicare, Managed Medicaid, Direct-to-Employer Corporate Health Units, ACA Individual Exchange, and Self-Pay/Cash Patients).';

-- 8. HEALTHCARE_CAMPAIGNS_CONFERENCES (Marketing Campaigns, Annual Conferences Held & Conference Information)
BEGIN
    EXECUTE IMMEDIATE 'DROP TABLE HEALTHCARE_CAMPAIGNS_CONFERENCES CASCADE CONSTRAINTS';
EXCEPTION
    WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF;
END;
/

CREATE TABLE HEALTHCARE_CAMPAIGNS_CONFERENCES (
    campaign_conf_id                    NUMBER          PRIMARY KEY,
    org_id                              VARCHAR2(20)    NOT NULL,
    org_name                            VARCHAR2(140)   NOT NULL,
    campaign_or_conference_name         VARCHAR2(200)   NOT NULL,
    event_year                          NUMBER(4)       NOT NULL,
    event_category                      VARCHAR2(100)   NOT NULL,
    annual_conferences_frequency        NUMBER(5)       NOT NULL,
    conference_city                     VARCHAR2(120)   NOT NULL,
    conference_format                   VARCHAR2(120)   NOT NULL,
    annual_attendees_count              NUMBER(8)       DEFAULT 0,
    cme_credits_offered                 NUMBER(5,1)     DEFAULT 0,
    clinical_or_marketing_theme         VARCHAR2(200)   NOT NULL,
    marketing_channel                   VARCHAR2(140)   NOT NULL,
    budget_spend_usd_millions           NUMBER(10,2)    NOT NULL,
    attributed_revenue_usd_millions     NUMBER(12,2)    NOT NULL,
    roi_multiplier                      NUMBER(6,2)     NOT NULL,
    new_patients_or_contracts           NUMBER(10)      DEFAULT 0,
    target_buyer_or_patient_group       VARCHAR2(160),
    duration_days                       NUMBER(4)       DEFAULT 3,
    updated_at                          TIMESTAMP       DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_hc_camp_org_yr ON HEALTHCARE_CAMPAIGNS_CONFERENCES(org_id, event_year, event_category);

COMMENT ON TABLE HEALTHCARE_CAMPAIGNS_CONFERENCES IS 'Healthcare marketing campaigns and annual medical/clinical conferences hosted or sponsored by the 25 organizations, tracking how many times they hold conferences annually, host cities, format (In-Person/Hybrid/Virtual), attendee counts, CME credits, marketing spend, attributed revenue, and ROI.';
COMMENT ON COLUMN HEALTHCARE_CAMPAIGNS_CONFERENCES.annual_conferences_frequency IS 'Number of times the healthcare organization holds major medical/industry conferences annually.';

-- 9. HEALTHCARE_AUDIT_LOG (Governance & Reversible DML Mutation Log)
BEGIN
    EXECUTE IMMEDIATE 'DROP TABLE HEALTHCARE_AUDIT_LOG CASCADE CONSTRAINTS';
EXCEPTION
    WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF;
END;
/

CREATE TABLE HEALTHCARE_AUDIT_LOG (
    audit_id            NUMBER          PRIMARY KEY,
    operation_type      VARCHAR2(40)    NOT NULL,
    target_table        VARCHAR2(50)    NOT NULL,
    target_pk           VARCHAR2(100)   NOT NULL,
    actor_identity      VARCHAR2(120)   DEFAULT 'gemini_enterprise_user',
    summary_description VARCHAR2(500),
    before_json         CLOB,
    after_json          CLOB,
    created_at          TIMESTAMP       DEFAULT CURRENT_TIMESTAMP
);

COMMENT ON TABLE HEALTHCARE_AUDIT_LOG IS 'Audit log tracking all DML mutations in INDUSTRY_HEALTHCARE with before/after JSON snapshots for instant rollback.';

-- 10. Analytical Views for Instant Healthcare Aggregations
CREATE OR REPLACE VIEW HEALTHCARE_ORG_360_SUMMARY_V AS
SELECT
    o.org_id,
    o.us_revenue_rank,
    o.org_name,
    o.ticker_or_ein,
    o.ownership_type,
    o.healthcare_sector,
    o.hq_city,
    o.hq_state,
    o.ceo_name,
    o.total_hospitals,
    o.total_clinics,
    o.licensed_beds,
    o.total_doctors,
    o.total_nurses,
    o.total_employees,
    o.annual_conferences_count,
    o.cms_star_rating_avg,
    f.fiscal_year AS latest_fiscal_year,
    f.revenue_usd_millions AS latest_revenue_usd_millions,
    f.patient_service_rev_millions AS latest_patient_rev_millions,
    f.ebitda_usd_millions AS latest_ebitda_usd_millions,
    f.net_income_usd_millions AS latest_net_income_usd_millions,
    f.total_debt_usd_millions AS latest_total_debt_usd_millions,
    f.operating_margin_pct AS latest_operating_margin_pct,
    f.charity_care_usd_millions AS latest_charity_care_millions,
    f.market_cap_usd_billions
FROM HEALTHCARE_ORGANIZATIONS o
LEFT JOIN HEALTHCARE_FINANCIALS f
    ON o.org_id = f.org_id
   AND f.fiscal_year = 2024
   AND f.fiscal_period = 'FY';

CREATE OR REPLACE VIEW HEALTHCARE_SERVICE_PERFORMANCE_V AS
SELECT
    org_id,
    MAX(org_name) AS org_name,
    selling_status,
    clinical_service_line,
    COUNT(*) AS service_count,
    ROUND(AVG(avg_reimbursement_usd), 2) AS avg_reimbursement_usd,
    ROUND(AVG(operating_margin_pct), 2) AS avg_operating_margin_pct,
    SUM(annual_procedure_volume) AS total_procedure_volume,
    ROUND(SUM(annual_revenue_usd_millions), 2) AS total_service_revenue_millions,
    ROUND(AVG(or_or_unit_utilization_pct), 2) AS avg_utilization_pct,
    ROUND(AVG(hcahps_satisfaction_pct), 2) AS avg_hcahps_satisfaction_pct
FROM HEALTHCARE_SERVICES_OPERATIONS
GROUP BY org_id, selling_status, clinical_service_line;

-- 11. Least-Privilege Grants from Schema Owner (INDUSTRY_HEALTHCARE) to Gemini App User (INDUSTRY_HEALTHCARE_APP)
BEGIN
    EXECUTE IMMEDIATE 'GRANT SELECT, INSERT, UPDATE, DELETE ON HEALTHCARE_ORGANIZATIONS TO INDUSTRY_HEALTHCARE_APP';
    EXECUTE IMMEDIATE 'GRANT SELECT, INSERT, UPDATE, DELETE ON HEALTHCARE_FINANCIALS TO INDUSTRY_HEALTHCARE_APP';
    EXECUTE IMMEDIATE 'GRANT SELECT, INSERT, UPDATE, DELETE ON HEALTHCARE_FACILITIES_LOCATIONS TO INDUSTRY_HEALTHCARE_APP';
    EXECUTE IMMEDIATE 'GRANT SELECT, INSERT, UPDATE, DELETE ON HEALTHCARE_EMPLOYEES_DEMOGRAPHICS TO INDUSTRY_HEALTHCARE_APP';
    EXECUTE IMMEDIATE 'GRANT SELECT, INSERT, UPDATE, DELETE ON HEALTHCARE_SERVICES_OPERATIONS TO INDUSTRY_HEALTHCARE_APP';
    EXECUTE IMMEDIATE 'GRANT SELECT, INSERT, UPDATE, DELETE ON HEALTHCARE_REGIONAL_DEMAND TO INDUSTRY_HEALTHCARE_APP';
    EXECUTE IMMEDIATE 'GRANT SELECT, INSERT, UPDATE, DELETE ON HEALTHCARE_BUYERS_PATIENTS_COMMERCIAL TO INDUSTRY_HEALTHCARE_APP';
    EXECUTE IMMEDIATE 'GRANT SELECT, INSERT, UPDATE, DELETE ON HEALTHCARE_CAMPAIGNS_CONFERENCES TO INDUSTRY_HEALTHCARE_APP';
    EXECUTE IMMEDIATE 'GRANT SELECT, INSERT, UPDATE, DELETE ON HEALTHCARE_AUDIT_LOG TO INDUSTRY_HEALTHCARE_APP';
    EXECUTE IMMEDIATE 'GRANT SELECT ON HEALTHCARE_ORG_360_SUMMARY_V TO INDUSTRY_HEALTHCARE_APP';
    EXECUTE IMMEDIATE 'GRANT SELECT ON HEALTHCARE_SERVICE_PERFORMANCE_V TO INDUSTRY_HEALTHCARE_APP';
EXCEPTION
    WHEN OTHERS THEN NULL;
END;
/
