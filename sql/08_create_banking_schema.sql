-- ============================================================================
-- 08_create_banking_schema.sql
-- Oracle Database Relational Schema for US Banking Industry Analytics (INDUSTRY_BANKING)
-- Covers the Top 50 Banks in the United States (Federal Reserve Large Commercial Banks,
-- FDIC Institution Directory & Summary of Deposits, SEC 10-K/10-Q Filings, and BLS):
--
-- Multi-Table Design:
--   1. BANKING_INSTITUTIONS        (Top 50 US Banks master profile, founders, HQ city/state, assets, deposits, branches, employees, avg salary)
--   2. BANKING_HISTORY_MILESTONES  (Founding history, founders, landmark mergers & acquisitions, charter milestones 1784-2025)
--   3. BANKING_FINANCIALS          (Multi-year & quarterly revenue, NII, net income, assets, deposits, loans, debt, CET1 ratio, NIM, ROE, ROA)
--   4. BANKING_LOCATIONS_CITIES    (City & metro branch networks, regional hubs, ATM counts, local deposit market share)
--   5. BANKING_EMPLOYEES_SALARIES  (Employees, positions, divisions, demographics, salary ranges, average base salary, bonus, total comp)
--   6. BANKING_PRODUCTS_SERVICES   (Banking products & services across consumer, cards, mortgage, commercial, wealth, treasury, investment banking)
--   7. BANKING_CLIENT_SEGMENTS     (Retail, affluent, HNW private bank, SMB, middle-market, institutional client segments)
--   8. BANKING_AUDIT_LOG           (Governed DML mutation audit log with before/after JSON snapshots)
-- ============================================================================

-- 1. BANKING_INSTITUTIONS (Top 50 US Banks Master Directory)
BEGIN
    EXECUTE IMMEDIATE 'DROP TABLE BANKING_INSTITUTIONS CASCADE CONSTRAINTS';
EXCEPTION
    WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF;
END;
/

CREATE TABLE BANKING_INSTITUTIONS (
    bank_id                     VARCHAR2(20)    PRIMARY KEY,
    us_asset_rank               NUMBER(4)       NOT NULL,
    bank_name                   VARCHAR2(120)   NOT NULL,
    holding_company_name        VARCHAR2(140)   NOT NULL,
    ticker_symbol               VARCHAR2(15)    NOT NULL,
    fdic_cert_number            NUMBER(8),
    rssd_id                     NUMBER(10),
    charter_type                VARCHAR2(80)    NOT NULL,
    bank_tier                   VARCHAR2(100)   NOT NULL,
    primary_regulator           VARCHAR2(60)    NOT NULL,
    founded_year                NUMBER(4)       NOT NULL,
    founders                    VARCHAR2(300)   NOT NULL,
    hq_city                     VARCHAR2(80)    NOT NULL,
    hq_state                    VARCHAR2(20)    NOT NULL,
    ceo_name                    VARCHAR2(120),
    total_assets_usd_billions   NUMBER(12,2)    NOT NULL,
    total_deposits_usd_billions NUMBER(12,2)    NOT NULL,
    total_loans_usd_billions    NUMBER(12,2)    NOT NULL,
    us_branch_count             NUMBER(6)       DEFAULT 0,
    atm_count                   NUMBER(7)       DEFAULT 0,
    total_employees             NUMBER(8)       DEFAULT 0,
    avg_employee_salary_usd     NUMBER(10,2)    DEFAULT 0,
    primary_brand_color         VARCHAR2(20),
    secondary_brand_color       VARCHAR2(20),
    brief_history               VARCHAR2(600),
    updated_at                  TIMESTAMP       DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_bank_inst_rank ON BANKING_INSTITUTIONS(us_asset_rank);
CREATE INDEX idx_bank_inst_state ON BANKING_INSTITUTIONS(hq_state);

COMMENT ON TABLE BANKING_INSTITUTIONS IS 'Master directory of the Top 50 Banks in the United States ranked by consolidated assets, including founders, founding year, headquarters city/state, FDIC certificate, total assets, deposits, loans, branch counts, employee counts,average salary, and historical overview.';
COMMENT ON COLUMN BANKING_INSTITUTIONS.bank_id IS 'Canonical bank identifier/ticker (e.g., JPM, BAC, C, WFC, GS, MS, USB, PNC, TFC, COF).';
COMMENT ON COLUMN BANKING_INSTITUTIONS.avg_employee_salary_usd IS 'Company-wide average annual employee base compensation in USD.';

-- 2. BANKING_HISTORY_MILESTONES (Founding, Founders, Mergers & Acquisitions, Charter History)
BEGIN
    EXECUTE IMMEDIATE 'DROP TABLE BANKING_HISTORY_MILESTONES CASCADE CONSTRAINTS';
EXCEPTION
    WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF;
END;
/

CREATE TABLE BANKING_HISTORY_MILESTONES (
    milestone_id                NUMBER          PRIMARY KEY,
    bank_id                     VARCHAR2(20)    NOT NULL,
    bank_name                   VARCHAR2(120)   NOT NULL,
    event_year                  NUMBER(4)       NOT NULL,
    event_type                  VARCHAR2(80)    NOT NULL,
    headline_title              VARCHAR2(240)   NOT NULL,
    counterparty_or_predecessor VARCHAR2(200),
    deal_value_usd_billions     NUMBER(10,2),
    founders_or_key_leaders     VARCHAR2(300),
    city                        VARCHAR2(80),
    state_code                  VARCHAR2(20),
    historical_impact_summary   VARCHAR2(800),
    updated_at                  TIMESTAMP       DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_bank_hist_bank_yr ON BANKING_HISTORY_MILESTONES(bank_id, event_year);

COMMENT ON TABLE BANKING_HISTORY_MILESTONES IS 'Chronological history of the Top 50 US banks from 1784 to 2025, documenting original founding events, founders, historic mergers and acquisitions (M&A), charter conversions, and digital banking milestones.';

-- 3. BANKING_FINANCIALS (Multi-Year & Quarterly Financials, Capital Ratios, NIM, ROE, ROA)
BEGIN
    EXECUTE IMMEDIATE 'DROP TABLE BANKING_FINANCIALS CASCADE CONSTRAINTS';
EXCEPTION
    WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF;
END;
/

CREATE TABLE BANKING_FINANCIALS (
    financial_id                        NUMBER          PRIMARY KEY,
    bank_id                             VARCHAR2(20)    NOT NULL,
    bank_name                           VARCHAR2(120)   NOT NULL,
    fiscal_year                         NUMBER(4)       NOT NULL,
    fiscal_period                       VARCHAR2(10)    DEFAULT 'FY',
    total_assets_usd_billions           NUMBER(12,2)    NOT NULL,
    total_deposits_usd_billions         NUMBER(12,2)    NOT NULL,
    total_loans_usd_billions            NUMBER(12,2)    NOT NULL,
    total_revenue_usd_millions          NUMBER(14,2)    NOT NULL,
    net_interest_income_usd_millions    NUMBER(14,2),
    non_interest_income_usd_millions    NUMBER(14,2),
    net_income_usd_millions             NUMBER(14,2),
    total_debt_usd_billions             NUMBER(12,2),
    shareholders_equity_usd_billions    NUMBER(12,2),
    cet1_capital_ratio_pct              NUMBER(6,2),
    tier1_leverage_ratio_pct            NUMBER(6,2),
    net_interest_margin_pct             NUMBER(6,2),
    return_on_assets_pct                NUMBER(6,2),
    return_on_equity_pct                NUMBER(6,2),
    efficiency_ratio_pct                NUMBER(6,2),
    non_performing_loans_pct            NUMBER(6,2),
    loan_to_deposit_ratio_pct           NUMBER(6,2),
    provision_for_credit_losses_millions NUMBER(12,2),
    market_cap_usd_billions             NUMBER(10,2),
    updated_at                          TIMESTAMP       DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_bank_fin_bank_yr ON BANKING_FINANCIALS(bank_id, fiscal_year, fiscal_period);

COMMENT ON TABLE BANKING_FINANCIALS IS 'Multi-year financial statements and regulatory ratios (2018-2024 annual FY and quarterly reports) for the Top 50 US banks, including total assets, deposits, loans, net interest income (NII), non-interest income, net income, debt, equity, CET1 capital ratio, NIM, ROA, ROE, and efficiency ratio.';

-- 4. BANKING_LOCATIONS_CITIES (Branch Footprint, Regional Hubs, Cities, Deposit Market Share)
BEGIN
    EXECUTE IMMEDIATE 'DROP TABLE BANKING_LOCATIONS_CITIES CASCADE CONSTRAINTS';
EXCEPTION
    WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF;
END;
/

CREATE TABLE BANKING_LOCATIONS_CITIES (
    location_id                 NUMBER          PRIMARY KEY,
    bank_id                     VARCHAR2(20)    NOT NULL,
    bank_name                   VARCHAR2(120)   NOT NULL,
    city                        VARCHAR2(80)    NOT NULL,
    state_code                  VARCHAR2(10)    NOT NULL,
    state_name                  VARCHAR2(60)    NOT NULL,
    us_region                   VARCHAR2(30)    NOT NULL,
    metro_area                  VARCHAR2(120)   NOT NULL,
    location_type               VARCHAR2(80)    NOT NULL,
    branch_count_in_market      NUMBER(6)       NOT NULL,
    atm_count_in_market         NUMBER(6)       NOT NULL,
    local_deposits_usd_millions NUMBER(14,2)    NOT NULL,
    deposit_market_share_pct    NUMBER(6,2),
    local_employees_estimate    NUMBER(8),
    private_wealth_office_flag  VARCHAR2(20)    DEFAULT 'YES',
    year_established_in_city    NUMBER(4),
    updated_at                  TIMESTAMP       DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_bank_loc_bank_city ON BANKING_LOCATIONS_CITIES(bank_id, state_code, city);
CREATE INDEX idx_bank_loc_region ON BANKING_LOCATIONS_CITIES(us_region);

COMMENT ON TABLE BANKING_LOCATIONS_CITIES IS 'City-level and metro-area branch networks, headquarters, regional commercial hubs, ATM counts, local FDIC deposits, and deposit market share across major US cities for the Top 50 banks.';

-- 5. BANKING_EMPLOYEES_SALARIES (Employees, Positions, Divisions, Demographics, Average Salaries & Bonuses)
BEGIN
    EXECUTE IMMEDIATE 'DROP TABLE BANKING_EMPLOYEES_SALARIES CASCADE CONSTRAINTS';
EXCEPTION
    WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF;
END;
/

CREATE TABLE BANKING_EMPLOYEES_SALARIES (
    emp_role_id                 NUMBER          PRIMARY KEY,
    bank_id                     VARCHAR2(20)    NOT NULL,
    bank_name                   VARCHAR2(120)   NOT NULL,
    position_title              VARCHAR2(120)   NOT NULL,
    division_department         VARCHAR2(80)    NOT NULL,
    seniority_level             VARCHAR2(60)    NOT NULL,
    headcount_estimate          NUMBER(8)       NOT NULL,
    pct_of_bank_workforce       NUMBER(6,2),
    avg_age                     NUMBER(4,1),
    female_pct                  NUMBER(5,2),
    male_pct                    NUMBER(5,2),
    diverse_representation_pct  NUMBER(5,2),
    salary_min_usd              NUMBER(10,2)    NOT NULL,
    salary_max_usd              NUMBER(10,2)    NOT NULL,
    avg_base_salary_usd         NUMBER(10,2)    NOT NULL,
    avg_annual_bonus_usd        NUMBER(10,2)    DEFAULT 0,
    total_comp_avg_usd          NUMBER(10,2)    NOT NULL,
    avg_tenure_years            NUMBER(5,2),
    annual_attrition_rate_pct   NUMBER(5,2),
    remote_hybrid_policy        VARCHAR2(40),
    updated_at                  TIMESTAMP       DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_bank_emp_bank_div ON BANKING_EMPLOYEES_SALARIES(bank_id, division_department);

COMMENT ON TABLE BANKING_EMPLOYEES_SALARIES IS 'Workforce breakdown, job positions, divisions, demographics, salary ranges (min, max, average base salary), annual bonuses, and total compensation across the Top 50 US banks.';

-- 6. BANKING_PRODUCTS_SERVICES (Products, Services, Rates/APY, Portfolio Balances, Digital Adoption)
BEGIN
    EXECUTE IMMEDIATE 'DROP TABLE BANKING_PRODUCTS_SERVICES CASCADE CONSTRAINTS';
EXCEPTION
    WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF;
END;
/

CREATE TABLE BANKING_PRODUCTS_SERVICES (
    product_id                          NUMBER          PRIMARY KEY,
    bank_id                             VARCHAR2(20)    NOT NULL,
    bank_name                           VARCHAR2(120)   NOT NULL,
    product_code                        VARCHAR2(40)    NOT NULL,
    product_name                        VARCHAR2(200)   NOT NULL,
    service_line                        VARCHAR2(80)    NOT NULL,
    product_category                    VARCHAR2(80)    NOT NULL,
    adoption_status                     VARCHAR2(40)    NOT NULL,
    interest_rate_or_apy_pct            NUMBER(6,2),
    annual_fee_usd                      NUMBER(8,2)     DEFAULT 0,
    min_balance_or_credit_score         NUMBER(10,2)    DEFAULT 0,
    active_accounts_thousands           NUMBER(12,2),
    portfolio_balance_usd_billions      NUMBER(12,2),
    annual_fee_or_interest_rev_millions NUMBER(12,2),
    digital_origination_pct             NUMBER(6,2),
    customer_satisfaction_score         NUMBER(4,2),
    target_client_segment               VARCHAR2(80),
    updated_at                          TIMESTAMP       DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_bank_prod_bank_line ON BANKING_PRODUCTS_SERVICES(bank_id, service_line);
CREATE INDEX idx_bank_prod_status ON BANKING_PRODUCTS_SERVICES(adoption_status);

COMMENT ON TABLE BANKING_PRODUCTS_SERVICES IS 'Catalog of financial products and banking services offered by the Top 50 US banks across Consumer Banking, Credit Cards, Mortgages, Commercial Lending, Treasury & Payments, Wealth Management, and Investment Banking.';
COMMENT ON COLUMN BANKING_PRODUCTS_SERVICES.adoption_status IS 'Product tier: FLAGSHIP_LEADER (market-leading volume), CORE_GROWING (expanding adoption), or LEGACY_NICHE (specialized/mature product).';

-- 7. BANKING_CLIENT_SEGMENTS (Client Segments, Relationship Balances, Digital Activity, NPS)
BEGIN
    EXECUTE IMMEDIATE 'DROP TABLE BANKING_CLIENT_SEGMENTS CASCADE CONSTRAINTS';
EXCEPTION
    WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF;
END;
/

CREATE TABLE BANKING_CLIENT_SEGMENTS (
    client_segment_id               NUMBER          PRIMARY KEY,
    bank_id                         VARCHAR2(20)    NOT NULL,
    bank_name                       VARCHAR2(120)   NOT NULL,
    segment_name                    VARCHAR2(100)   NOT NULL,
    client_type                     VARCHAR2(40)    NOT NULL,
    total_clients_thousands         NUMBER(12,2)    NOT NULL,
    share_of_deposits_pct           NUMBER(6,2)     NOT NULL,
    avg_relationship_balance_usd    NUMBER(14,2)    NOT NULL,
    products_per_client             NUMBER(5,2)     NOT NULL,
    digital_mobile_active_pct       NUMBER(6,2),
    annual_revenue_per_client_usd   NUMBER(12,2),
    net_promoter_score              NUMBER(5,1),
    annual_churn_rate_pct           NUMBER(5,2),
    primary_region                  VARCHAR2(30),
    updated_at                      TIMESTAMP       DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_bank_cli_bank_seg ON BANKING_CLIENT_SEGMENTS(bank_id, client_type);

COMMENT ON TABLE BANKING_CLIENT_SEGMENTS IS 'Client segmentation across Consumer, Affluent, High-Net-Worth Private Bank, Small Business (SMB), Middle-Market Commercial, and Institutional clients for the Top 50 US banks.';

-- 8. BANKING_AUDIT_LOG (Governance & Reversible DML Mutation Log)
BEGIN
    EXECUTE IMMEDIATE 'DROP TABLE BANKING_AUDIT_LOG CASCADE CONSTRAINTS';
EXCEPTION
    WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF;
END;
/

CREATE TABLE BANKING_AUDIT_LOG (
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

COMMENT ON TABLE BANKING_AUDIT_LOG IS 'Audit log tracking all DML mutations in INDUSTRY_BANKING with before/after JSON snapshots for instant rollback.';

-- 9. Analytical Views for Instant Banking Aggregations
CREATE OR REPLACE VIEW BANKING_INSTITUTION_360_V AS
SELECT
    b.bank_id,
    b.us_asset_rank,
    b.bank_name,
    b.holding_company_name,
    b.ticker_symbol,
    b.bank_tier,
    b.founded_year,
    b.founders,
    b.hq_city,
    b.hq_state,
    b.ceo_name,
    b.total_assets_usd_billions,
    b.total_deposits_usd_billions,
    b.total_loans_usd_billions,
    b.us_branch_count,
    b.atm_count,
    b.total_employees,
    b.avg_employee_salary_usd,
    f.fiscal_year AS latest_fiscal_year,
    f.total_revenue_usd_millions AS latest_revenue_usd_millions,
    f.net_interest_income_usd_millions AS latest_nii_usd_millions,
    f.net_income_usd_millions AS latest_net_income_usd_millions,
    f.cet1_capital_ratio_pct,
    f.net_interest_margin_pct,
    f.return_on_equity_pct,
    f.efficiency_ratio_pct,
    f.market_cap_usd_billions
FROM BANKING_INSTITUTIONS b
LEFT JOIN BANKING_FINANCIALS f
    ON b.bank_id = f.bank_id
   AND f.fiscal_year = 2024
   AND f.fiscal_period = 'FY';

CREATE OR REPLACE VIEW BANKING_PRODUCT_PORTFOLIO_V AS
SELECT
    bank_id,
    MAX(bank_name) AS bank_name,
    service_line,
    adoption_status,
    COUNT(*) AS product_count,
    ROUND(AVG(interest_rate_or_apy_pct), 2) AS avg_rate_or_apy_pct,
    ROUND(SUM(active_accounts_thousands), 2) AS total_active_accounts_thousands,
    ROUND(SUM(portfolio_balance_usd_billions), 2) AS total_portfolio_balance_billions,
    ROUND(SUM(annual_fee_or_interest_rev_millions), 2) AS total_service_revenue_millions,
    ROUND(AVG(digital_origination_pct), 2) AS avg_digital_origination_pct
FROM BANKING_PRODUCTS_SERVICES
GROUP BY bank_id, service_line, adoption_status;

-- 10. Least-Privilege Grants from Schema Owner (INDUSTRY_BANKING) to Gemini App User (INDUSTRY_BANKING_APP)
BEGIN
    EXECUTE IMMEDIATE 'GRANT SELECT, INSERT, UPDATE, DELETE ON BANKING_INSTITUTIONS TO INDUSTRY_BANKING_APP';
    EXECUTE IMMEDIATE 'GRANT SELECT, INSERT, UPDATE, DELETE ON BANKING_HISTORY_MILESTONES TO INDUSTRY_BANKING_APP';
    EXECUTE IMMEDIATE 'GRANT SELECT, INSERT, UPDATE, DELETE ON BANKING_FINANCIALS TO INDUSTRY_BANKING_APP';
    EXECUTE IMMEDIATE 'GRANT SELECT, INSERT, UPDATE, DELETE ON BANKING_LOCATIONS_CITIES TO INDUSTRY_BANKING_APP';
    EXECUTE IMMEDIATE 'GRANT SELECT, INSERT, UPDATE, DELETE ON BANKING_EMPLOYEES_SALARIES TO INDUSTRY_BANKING_APP';
    EXECUTE IMMEDIATE 'GRANT SELECT, INSERT, UPDATE, DELETE ON BANKING_PRODUCTS_SERVICES TO INDUSTRY_BANKING_APP';
    EXECUTE IMMEDIATE 'GRANT SELECT, INSERT, UPDATE, DELETE ON BANKING_CLIENT_SEGMENTS TO INDUSTRY_BANKING_APP';
    EXECUTE IMMEDIATE 'GRANT SELECT, INSERT, UPDATE, DELETE ON BANKING_AUDIT_LOG TO INDUSTRY_BANKING_APP';
    EXECUTE IMMEDIATE 'GRANT SELECT ON BANKING_INSTITUTION_360_V TO INDUSTRY_BANKING_APP';
    EXECUTE IMMEDIATE 'GRANT SELECT ON BANKING_PRODUCT_PORTFOLIO_V TO INDUSTRY_BANKING_APP';
EXCEPTION
    WHEN OTHERS THEN NULL;
END;
/
