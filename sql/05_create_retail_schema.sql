-- ============================================================================
-- 05_create_retail_schema.sql
-- Oracle Database Relational Schema for US Retail Industry Analytics (INDUSTRY_RETAIL)
-- Covers the Top 20 US Retail Leaders:
--   Walmart, Amazon, Costco Wholesale, Kroger, The Home Depot, CVS Health,
--   Walgreens Boots Alliance, Target, Lowe's Companies, Albertsons Companies,
--   Apple Inc., Publix Super Markets, Ahold Delhaize USA, Aldi U.S.,
--   TJX Companies, H-E-B, Dollar General, Best Buy, Ace Hardware, Macy's Inc.
--
-- Multi-Table Design:
--   1. RETAIL_COMPANIES              (Master corporate profile, stores, employees, annual sales frequency)
--   2. RETAIL_FINANCIALS             (Multi-year & quarterly revenue, debt, margins, cash flow, inventory turnover)
--   3. RETAIL_STORES_LOCATIONS       (Store counts, state/metro footprint, sq ft, sales/sqft, foot traffic)
--   4. RETAIL_EMPLOYEES_DEMOGRAPHICS (Workforce headcount, age cohorts, demographics, salary ranges by position)
--   5. RETAIL_PRODUCTS               (Top-selling, steady-selling, and not-selling products, SKU, margins, sell-through)
--   6. RETAIL_REGIONAL_DEMAND        (Regions with highest demand, demand index, online vs in-store, basket size)
--   7. RETAIL_BUYER_SEGMENTS         (Types of buyers, generational cohorts, income tiers, channel preference, spend)
--   8. RETAIL_CAMPAIGNS_MARKETING    (Marketing campaigns, ad spend, ROAS, discounts, annual sales events count)
--   9. RETAIL_AUDIT_LOG              (Governed DML mutation audit log with before/after JSON snapshots)
-- ============================================================================

-- 1. RETAIL_COMPANIES (Top 20 US Retailers Master Table)
BEGIN
    EXECUTE IMMEDIATE 'DROP TABLE RETAIL_COMPANIES CASCADE CONSTRAINTS';
EXCEPTION
    WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF;
END;
/

CREATE TABLE RETAIL_COMPANIES (
    company_id                  VARCHAR2(20)    PRIMARY KEY,
    company_name                VARCHAR2(120)   NOT NULL,
    ticker_symbol               VARCHAR2(15)    NOT NULL,
    ownership_type              VARCHAR2(40)    NOT NULL,
    retail_segment              VARCHAR2(60)    NOT NULL,
    sub_sector                  VARCHAR2(80),
    founded_year                NUMBER(4)       NOT NULL,
    founder_names               VARCHAR2(200),
    hq_city                     VARCHAR2(80)    NOT NULL,
    hq_state                    VARCHAR2(10)    NOT NULL,
    ceo_name                    VARCHAR2(100),
    total_us_stores             NUMBER(8)       DEFAULT 0,
    total_global_stores         NUMBER(8)       DEFAULT 0,
    total_employees             NUMBER(10)      DEFAULT 0,
    annual_sales_events_count   NUMBER(5)       DEFAULT 0,
    ecommerce_share_pct         NUMBER(6,2)     DEFAULT 0,
    loyalty_program_name        VARCHAR2(100),
    loyalty_members_millions    NUMBER(8,2)     DEFAULT 0,
    primary_brand_color         VARCHAR2(20),
    secondary_brand_color       VARCHAR2(20),
    company_description         VARCHAR2(600),
    updated_at                  TIMESTAMP       DEFAULT CURRENT_TIMESTAMP
);

COMMENT ON TABLE RETAIL_COMPANIES IS 'Master directory of the 20 leading US retail companies (Walmart, Amazon, Costco, Kroger, Home Depot, CVS, Walgreens, Target, Lowes, Albertsons, Apple, Publix, Ahold Delhaize, Aldi, TJX, H-E-B, Dollar General, Best Buy, Ace Hardware, Macys) with store counts, employee counts, loyalty programs, and annual sales frequency.';
COMMENT ON COLUMN RETAIL_COMPANIES.company_id IS 'Canonical retailer identifier (e.g., WMT, AMZN, COST, KR, HD, CVS, WBA, TGT, LOW, ACI, AAPL, PUBLIX, ADUSA, ALDI, TJX, HEB, DG, BBY, ACE, MACYS).';
COMMENT ON COLUMN RETAIL_COMPANIES.annual_sales_events_count IS 'Total number of major promotional sales events held annually by the retailer.';

-- 2. RETAIL_FINANCIALS (Company Financials, Revenue, Debt, Margins, Cash Flow)
BEGIN
    EXECUTE IMMEDIATE 'DROP TABLE RETAIL_FINANCIALS CASCADE CONSTRAINTS';
EXCEPTION
    WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF;
END;
/

CREATE TABLE RETAIL_FINANCIALS (
    financial_id                        NUMBER          PRIMARY KEY,
    company_id                          VARCHAR2(20)    NOT NULL,
    company_name                        VARCHAR2(120)   NOT NULL,
    fiscal_year                         NUMBER(4)       NOT NULL,
    fiscal_period                       VARCHAR2(10)    DEFAULT 'FY',
    revenue_usd_millions                NUMBER(14,2)    NOT NULL,
    us_retail_revenue_usd_millions      NUMBER(14,2),
    ecommerce_revenue_usd_millions      NUMBER(14,2),
    gross_profit_usd_millions           NUMBER(14,2),
    operating_income_usd_millions       NUMBER(14,2),
    net_income_usd_millions             NUMBER(14,2),
    total_debt_usd_millions             NUMBER(14,2),
    long_term_debt_usd_millions         NUMBER(14,2),
    cash_and_equivalents_usd_millions   NUMBER(14,2),
    total_assets_usd_millions           NUMBER(14,2),
    shareholders_equity_usd_millions    NUMBER(14,2),
    debt_to_equity_ratio                NUMBER(8,2),
    gross_margin_pct                    NUMBER(6,2),
    operating_margin_pct                NUMBER(6,2),
    net_margin_pct                      NUMBER(6,2),
    same_store_sales_growth_pct         NUMBER(6,2),
    capex_usd_millions                  NUMBER(12,2),
    free_cash_flow_usd_millions         NUMBER(12,2),
    inventory_turnover_ratio            NUMBER(6,2),
    market_cap_usd_billions             NUMBER(10,2),
    updated_at                          TIMESTAMP       DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_retail_fin_comp_yr ON RETAIL_FINANCIALS(company_id, fiscal_year, fiscal_period);

COMMENT ON TABLE RETAIL_FINANCIALS IS 'Historical financial performance (2015-2025 annual FY and quarterly filings) for the 20 retail leaders including total revenue, e-commerce revenue, gross profit, operating income, net income, total debt, long-term debt, cash, assets, equity, margins, same-store sales growth, and inventory turnover.';
COMMENT ON COLUMN RETAIL_FINANCIALS.fiscal_period IS 'FY for full fiscal year summary, or Q1, Q2, Q3, Q4 for quarterly reporting.';
COMMENT ON COLUMN RETAIL_FINANCIALS.total_debt_usd_millions IS 'Total short-term and long-term debt obligations in millions of USD.';

-- 3. RETAIL_STORES_LOCATIONS (Store Footprint, Locations, Formats, Sales/SqFt)
BEGIN
    EXECUTE IMMEDIATE 'DROP TABLE RETAIL_STORES_LOCATIONS CASCADE CONSTRAINTS';
EXCEPTION
    WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF;
END;
/

CREATE TABLE RETAIL_STORES_LOCATIONS (
    location_id                         NUMBER          PRIMARY KEY,
    company_id                          VARCHAR2(20)    NOT NULL,
    company_name                        VARCHAR2(120)   NOT NULL,
    state_code                          VARCHAR2(10)    NOT NULL,
    state_name                          VARCHAR2(60)    NOT NULL,
    us_region                           VARCHAR2(30)    NOT NULL,
    primary_metro_area                  VARCHAR2(100)   NOT NULL,
    store_format                        VARCHAR2(80)    NOT NULL,
    store_count                         NUMBER(6)       NOT NULL,
    avg_store_sqft                      NUMBER(8),
    total_retail_sqft                   NUMBER(12),
    distribution_centers_in_state       NUMBER(4)       DEFAULT 0,
    avg_annual_store_revenue_millions   NUMBER(10,2),
    sales_per_sqft_usd                  NUMBER(10,2),
    annual_foot_traffic_millions        NUMBER(10,2),
    curbside_pickup_enabled             VARCHAR2(20)    DEFAULT 'YES',
    same_day_delivery_enabled           VARCHAR2(20)    DEFAULT 'YES',
    yoy_store_count_change              NUMBER(5)       DEFAULT 0,
    updated_at                          TIMESTAMP       DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_retail_loc_comp_state ON RETAIL_STORES_LOCATIONS(company_id, state_code);
CREATE INDEX idx_retail_loc_region ON RETAIL_STORES_LOCATIONS(us_region);

COMMENT ON TABLE RETAIL_STORES_LOCATIONS IS 'State-by-state and metro-level store locations, store formats, square footage, distribution centers, average store revenue, sales per square foot, and annual foot traffic across all 20 retailers.';

-- 4. RETAIL_EMPLOYEES_DEMOGRAPHICS (Employee Counts, Ages, Demographics, Salary Ranges per Position)
BEGIN
    EXECUTE IMMEDIATE 'DROP TABLE RETAIL_EMPLOYEES_DEMOGRAPHICS CASCADE CONSTRAINTS';
EXCEPTION
    WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF;
END;
/

CREATE TABLE RETAIL_EMPLOYEES_DEMOGRAPHICS (
    emp_demo_id                         NUMBER          PRIMARY KEY,
    company_id                          VARCHAR2(20)    NOT NULL,
    company_name                        VARCHAR2(120)   NOT NULL,
    position_title                      VARCHAR2(100)   NOT NULL,
    position_category                   VARCHAR2(50)    NOT NULL,
    department                          VARCHAR2(60)    NOT NULL,
    employment_type                     VARCHAR2(30)    DEFAULT 'FULL_TIME',
    headcount_estimate                  NUMBER(10)      NOT NULL,
    pct_of_company_workforce            NUMBER(6,2),
    avg_age                             NUMBER(4,1),
    age_range_18_24_pct                 NUMBER(5,2),
    age_range_25_34_pct                 NUMBER(5,2),
    age_range_35_49_pct                 NUMBER(5,2),
    age_range_50_plus_pct               NUMBER(5,2),
    female_pct                          NUMBER(5,2),
    male_pct                            NUMBER(5,2),
    diverse_underrepresented_pct        NUMBER(5,2),
    salary_min_usd                      NUMBER(10,2)    NOT NULL,
    salary_max_usd                      NUMBER(10,2)    NOT NULL,
    salary_median_usd                   NUMBER(10,2)    NOT NULL,
    hourly_wage_avg_usd                 NUMBER(8,2),
    bonus_eligible_flag                 VARCHAR2(20)    DEFAULT 'YES',
    annual_turnover_rate_pct            NUMBER(5,2),
    avg_tenure_years                    NUMBER(5,2),
    updated_at                          TIMESTAMP       DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_retail_emp_comp_pos ON RETAIL_EMPLOYEES_DEMOGRAPHICS(company_id, position_category);

COMMENT ON TABLE RETAIL_EMPLOYEES_DEMOGRAPHICS IS 'Workforce demographics, headcount, age cohort distribution (18-24, 25-34, 35-49, 50+), gender/diversity percentages, and salary ranges (min, max, median, hourly wage) by position across the 20 retail companies.';

-- 5. RETAIL_PRODUCTS (Top-Selling, Steady-Selling, and Not-Selling Products)
BEGIN
    EXECUTE IMMEDIATE 'DROP TABLE RETAIL_PRODUCTS CASCADE CONSTRAINTS';
EXCEPTION
    WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF;
END;
/

CREATE TABLE RETAIL_PRODUCTS (
    product_id                          NUMBER          PRIMARY KEY,
    company_id                          VARCHAR2(20)    NOT NULL,
    company_name                        VARCHAR2(120)   NOT NULL,
    sku_code                            VARCHAR2(40)    NOT NULL,
    product_name                        VARCHAR2(160)   NOT NULL,
    brand_name                          VARCHAR2(100)   NOT NULL,
    product_category                    VARCHAR2(60)    NOT NULL,
    sub_category                        VARCHAR2(80),
    is_private_label                    VARCHAR2(20)    DEFAULT 'NO',
    selling_status                      VARCHAR2(30)    NOT NULL,
    unit_price_usd                      NUMBER(10,2)    NOT NULL,
    gross_margin_pct                    NUMBER(6,2),
    annual_units_sold_thousands         NUMBER(12,2),
    annual_revenue_usd_millions         NUMBER(12,2),
    inventory_days_on_hand              NUMBER(6,1),
    sell_through_rate_pct               NUMBER(6,2),
    return_rate_pct                     NUMBER(6,2),
    customer_rating                     NUMBER(3,2),
    top_demand_region                   VARCHAR2(30),
    primary_buyer_segment               VARCHAR2(80),
    markdown_pct                        NUMBER(5,2)     DEFAULT 0,
    updated_at                          TIMESTAMP       DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_retail_prod_comp_status ON RETAIL_PRODUCTS(company_id, selling_status);
CREATE INDEX idx_retail_prod_cat ON RETAIL_PRODUCTS(product_category);

COMMENT ON TABLE RETAIL_PRODUCTS IS 'Product catalog and sales velocity tracking for the 20 retailers, categorizing items into TOP_SELLING, STEADY_SELLING, and NOT_SELLING (slow-moving/overstock) with unit prices, margins, annual units sold, revenue, sell-through rates, and return rates.';
COMMENT ON COLUMN RETAIL_PRODUCTS.selling_status IS 'Product performance classification: TOP_SELLING (bestsellers/high velocity), STEADY_SELLING (core assortment), or NOT_SELLING (underperforming/clearance/low sell-through).';

-- 6. RETAIL_REGIONAL_DEMAND (Regions with Most Demand, Seasonal Demand, Online vs In-Store)
BEGIN
    EXECUTE IMMEDIATE 'DROP TABLE RETAIL_REGIONAL_DEMAND CASCADE CONSTRAINTS';
EXCEPTION
    WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF;
END;
/

CREATE TABLE RETAIL_REGIONAL_DEMAND (
    demand_id                           NUMBER          PRIMARY KEY,
    company_id                          VARCHAR2(20)    NOT NULL,
    company_name                        VARCHAR2(120)   NOT NULL,
    us_region                           VARCHAR2(30)    NOT NULL,
    census_division                     VARCHAR2(50)    NOT NULL,
    top_metro_market                    VARCHAR2(100)   NOT NULL,
    fiscal_year                         NUMBER(4)       NOT NULL,
    quarter                             VARCHAR2(10)    NOT NULL,
    demand_index_score                  NUMBER(6,2)     NOT NULL,
    demand_rank                         NUMBER(3)       NOT NULL,
    regional_revenue_share_pct          NUMBER(6,2),
    regional_revenue_usd_millions       NUMBER(12,2),
    yoy_demand_growth_pct               NUMBER(6,2),
    online_revenue_share_pct            NUMBER(6,2),
    instore_revenue_share_pct           NUMBER(6,2),
    top_product_category                VARCHAR2(60),
    slowest_product_category            VARCHAR2(60),
    avg_basket_size_usd                 NUMBER(8,2),
    order_frequency_per_year            NUMBER(6,2),
    population_reach_millions           NUMBER(8,2),
    updated_at                          TIMESTAMP       DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_retail_dem_comp_reg ON RETAIL_REGIONAL_DEMAND(company_id, us_region, fiscal_year);

COMMENT ON TABLE RETAIL_REGIONAL_DEMAND IS 'Regional consumer demand analytics across US Regions (South, West, Midwest, Northeast) and Census Divisions, ranking where demand is highest, regional revenue share, online vs. in-store split, top/slowest categories, and basket size.';

-- 7. RETAIL_BUYER_SEGMENTS (Types of Buyers, Demographics, Spending Habits, Channels)
BEGIN
    EXECUTE IMMEDIATE 'DROP TABLE RETAIL_BUYER_SEGMENTS CASCADE CONSTRAINTS';
EXCEPTION
    WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF;
END;
/

CREATE TABLE RETAIL_BUYER_SEGMENTS (
    buyer_segment_id                    NUMBER          PRIMARY KEY,
    company_id                          VARCHAR2(20)    NOT NULL,
    company_name                        VARCHAR2(120)   NOT NULL,
    buyer_type_name                     VARCHAR2(100)   NOT NULL,
    generation_cohort                   VARCHAR2(50)    NOT NULL,
    age_bracket                         VARCHAR2(30)    NOT NULL,
    household_income_tier               VARCHAR2(60)    NOT NULL,
    share_of_customer_base_pct          NUMBER(6,2)     NOT NULL,
    share_of_total_spend_pct            NUMBER(6,2)     NOT NULL,
    avg_transaction_value_usd           NUMBER(8,2)     NOT NULL,
    annual_visits_or_orders             NUMBER(6,1)     NOT NULL,
    annual_spend_per_buyer_usd          NUMBER(10,2)    NOT NULL,
    preferred_channel                   VARCHAR2(40)    NOT NULL,
    loyalty_member_penetration_pct      NUMBER(6,2),
    price_sensitivity_level             VARCHAR2(30),
    top_purchased_category              VARCHAR2(60),
    churn_risk_pct                      NUMBER(5,2),
    updated_at                          TIMESTAMP       DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_retail_buyer_comp ON RETAIL_BUYER_SEGMENTS(company_id, buyer_type_name);

COMMENT ON TABLE RETAIL_BUYER_SEGMENTS IS 'Customer segmentation and buyer persona profiles for each retailer, detailing buyer types, generation cohorts (Gen Z, Millennials, Gen X, Boomers), income tiers, basket size, annual order frequency, preferred shopping channel, and loyalty penetration.';

-- 8. RETAIL_CAMPAIGNS_MARKETING (Marketing Campaigns, Ad Spend, ROAS, Annual Sales Frequency)
BEGIN
    EXECUTE IMMEDIATE 'DROP TABLE RETAIL_CAMPAIGNS_MARKETING CASCADE CONSTRAINTS';
EXCEPTION
    WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF;
END;
/

CREATE TABLE RETAIL_CAMPAIGNS_MARKETING (
    campaign_id                         NUMBER          PRIMARY KEY,
    company_id                          VARCHAR2(20)    NOT NULL,
    company_name                        VARCHAR2(120)   NOT NULL,
    campaign_name                       VARCHAR2(140)   NOT NULL,
    campaign_year                       NUMBER(4)       NOT NULL,
    season_or_holiday                   VARCHAR2(60)    NOT NULL,
    sale_event_type                     VARCHAR2(60)    NOT NULL,
    annual_sales_frequency              NUMBER(4)       NOT NULL,
    marketing_channel                   VARCHAR2(60)    NOT NULL,
    ad_spend_usd_millions               NUMBER(10,2)    NOT NULL,
    attributed_revenue_usd_millions     NUMBER(12,2)    NOT NULL,
    roas_multiplier                     NUMBER(6,2)     NOT NULL,
    impressions_millions                NUMBER(10,2),
    conversion_rate_pct                 NUMBER(6,2),
    avg_discount_pct                    NUMBER(5,2),
    customer_acquisition_cost_usd       NUMBER(8,2),
    new_customers_acquired_thousands    NUMBER(10,2),
    target_buyer_segment                VARCHAR2(100),
    duration_days                       NUMBER(4),
    updated_at                          TIMESTAMP       DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_retail_camp_comp_yr ON RETAIL_CAMPAIGNS_MARKETING(company_id, campaign_year);

COMMENT ON TABLE RETAIL_CAMPAIGNS_MARKETING IS 'Marketing campaigns, promotional events, ad spend, return on ad spend (ROAS), discount depth, and annual sales frequency (how many times each retailer holds major sales events annually).';

-- 9. RETAIL_AUDIT_LOG (Governance & Reversible DML Mutation Log)
BEGIN
    EXECUTE IMMEDIATE 'DROP TABLE RETAIL_AUDIT_LOG CASCADE CONSTRAINTS';
EXCEPTION
    WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF;
END;
/

CREATE TABLE RETAIL_AUDIT_LOG (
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

COMMENT ON TABLE RETAIL_AUDIT_LOG IS 'Audit log tracking all DML mutations in INDUSTRY_RETAIL with before/after JSON snapshots for instant rollback.';

-- 10. Analytical Views for Instant Retail Aggregations
CREATE OR REPLACE VIEW RETAIL_COMPANY_360_SUMMARY_V AS
SELECT
    c.company_id,
    c.company_name,
    c.ticker_symbol,
    c.retail_segment,
    c.hq_city,
    c.hq_state,
    c.total_us_stores,
    c.total_global_stores,
    c.total_employees,
    c.annual_sales_events_count,
    c.ecommerce_share_pct,
    c.loyalty_program_name,
    c.loyalty_members_millions,
    f.fiscal_year AS latest_fiscal_year,
    f.revenue_usd_millions AS latest_revenue_usd_millions,
    f.net_income_usd_millions AS latest_net_income_usd_millions,
    f.total_debt_usd_millions AS latest_total_debt_usd_millions,
    f.gross_margin_pct AS latest_gross_margin_pct,
    f.operating_margin_pct AS latest_operating_margin_pct,
    f.market_cap_usd_billions
FROM RETAIL_COMPANIES c
LEFT JOIN RETAIL_FINANCIALS f
    ON c.company_id = f.company_id
   AND f.fiscal_year = 2024
   AND f.fiscal_period = 'FY';

CREATE OR REPLACE VIEW RETAIL_PRODUCT_PERFORMANCE_V AS
SELECT
    company_id,
    MAX(company_name) AS company_name,
    selling_status,
    product_category,
    COUNT(*) AS product_count,
    ROUND(AVG(unit_price_usd), 2) AS avg_unit_price_usd,
    ROUND(AVG(gross_margin_pct), 2) AS avg_gross_margin_pct,
    ROUND(SUM(annual_revenue_usd_millions), 2) AS total_category_revenue_millions,
    ROUND(AVG(sell_through_rate_pct), 2) AS avg_sell_through_rate_pct,
    ROUND(AVG(return_rate_pct), 2) AS avg_return_rate_pct
FROM RETAIL_PRODUCTS
GROUP BY company_id, selling_status, product_category;

-- 11. Least-Privilege Grants from Schema Owner (INDUSTRY_RETAIL) to Gemini App User (INDUSTRY_RETAIL_APP)
BEGIN
    EXECUTE IMMEDIATE 'GRANT SELECT, INSERT, UPDATE, DELETE ON RETAIL_COMPANIES TO INDUSTRY_RETAIL_APP';
    EXECUTE IMMEDIATE 'GRANT SELECT, INSERT, UPDATE, DELETE ON RETAIL_FINANCIALS TO INDUSTRY_RETAIL_APP';
    EXECUTE IMMEDIATE 'GRANT SELECT, INSERT, UPDATE, DELETE ON RETAIL_STORES_LOCATIONS TO INDUSTRY_RETAIL_APP';
    EXECUTE IMMEDIATE 'GRANT SELECT, INSERT, UPDATE, DELETE ON RETAIL_EMPLOYEES_DEMOGRAPHICS TO INDUSTRY_RETAIL_APP';
    EXECUTE IMMEDIATE 'GRANT SELECT, INSERT, UPDATE, DELETE ON RETAIL_PRODUCTS TO INDUSTRY_RETAIL_APP';
    EXECUTE IMMEDIATE 'GRANT SELECT, INSERT, UPDATE, DELETE ON RETAIL_REGIONAL_DEMAND TO INDUSTRY_RETAIL_APP';
    EXECUTE IMMEDIATE 'GRANT SELECT, INSERT, UPDATE, DELETE ON RETAIL_BUYER_SEGMENTS TO INDUSTRY_RETAIL_APP';
    EXECUTE IMMEDIATE 'GRANT SELECT, INSERT, UPDATE, DELETE ON RETAIL_CAMPAIGNS_MARKETING TO INDUSTRY_RETAIL_APP';
    EXECUTE IMMEDIATE 'GRANT SELECT, INSERT, UPDATE, DELETE ON RETAIL_AUDIT_LOG TO INDUSTRY_RETAIL_APP';
    EXECUTE IMMEDIATE 'GRANT SELECT ON RETAIL_COMPANY_360_SUMMARY_V TO INDUSTRY_RETAIL_APP';
    EXECUTE IMMEDIATE 'GRANT SELECT ON RETAIL_PRODUCT_PERFORMANCE_V TO INDUSTRY_RETAIL_APP';
EXCEPTION
    WHEN OTHERS THEN NULL;
END;
/
