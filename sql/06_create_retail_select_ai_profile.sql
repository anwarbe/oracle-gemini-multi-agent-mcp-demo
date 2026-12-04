-- ============================================================================
-- 06_create_retail_select_ai_profile.sql
-- Configures an optional Oracle Autonomous AI Database Select AI (DBMS_CLOUD_AI)
-- Profile (`INDUSTRY_RETAIL_AGENT`) targeting schema `INDUSTRY_RETAIL` so the
-- Marketplace Oracle AI Database Agent and INDUSTRY_RETAIL_APP can query all
-- RETAIL_* tables via natural language (when hosted on Autonomous AI Database).
-- ============================================================================

BEGIN
    DBMS_CLOUD_AI.SET_ATTRIBUTE(
        profile_name    => 'INDUSTRY_RETAIL_AGENT',
        attribute_name  => 'model',
        attribute_value => 'gemini-2.5-flash'
    );
    DBMS_CLOUD_AI.SET_ATTRIBUTE(
        profile_name    => 'INDUSTRY_RETAIL_AGENT',
        attribute_name  => 'max_tokens',
        attribute_value => '8192'
    );
    DBMS_CLOUD_AI.SET_ATTRIBUTE(
        profile_name    => 'INDUSTRY_RETAIL_AGENT',
        attribute_name  => 'max_reasoning_tokens',
        attribute_value => '0'
    );
    DBMS_CLOUD_AI.SET_ATTRIBUTE(
        profile_name    => 'INDUSTRY_RETAIL_AGENT',
        attribute_name  => 'temperature',
        attribute_value => '0'
    );
    DBMS_CLOUD_AI.SET_ATTRIBUTE(
        profile_name    => 'INDUSTRY_RETAIL_AGENT',
        attribute_name  => 'comments',
        attribute_value => 'true'
    );
    DBMS_CLOUD_AI.SET_ATTRIBUTE(
        profile_name    => 'INDUSTRY_RETAIL_AGENT',
        attribute_name  => 'object_list',
        attribute_value => JSON_ARRAY(
            JSON_OBJECT('owner' VALUE 'INDUSTRY_RETAIL', 'name' VALUE 'RETAIL_COMPANIES'),
            JSON_OBJECT('owner' VALUE 'INDUSTRY_RETAIL', 'name' VALUE 'RETAIL_FINANCIALS'),
            JSON_OBJECT('owner' VALUE 'INDUSTRY_RETAIL', 'name' VALUE 'RETAIL_STORES_LOCATIONS'),
            JSON_OBJECT('owner' VALUE 'INDUSTRY_RETAIL', 'name' VALUE 'RETAIL_EMPLOYEES_DEMOGRAPHICS'),
            JSON_OBJECT('owner' VALUE 'INDUSTRY_RETAIL', 'name' VALUE 'RETAIL_PRODUCTS'),
            JSON_OBJECT('owner' VALUE 'INDUSTRY_RETAIL', 'name' VALUE 'RETAIL_REGIONAL_DEMAND'),
            JSON_OBJECT('owner' VALUE 'INDUSTRY_RETAIL', 'name' VALUE 'RETAIL_BUYER_SEGMENTS'),
            JSON_OBJECT('owner' VALUE 'INDUSTRY_RETAIL', 'name' VALUE 'RETAIL_CAMPAIGNS_MARKETING'),
            JSON_OBJECT('owner' VALUE 'INDUSTRY_RETAIL', 'name' VALUE 'RETAIL_COMPANY_360_SUMMARY_V'),
            JSON_OBJECT('owner' VALUE 'INDUSTRY_RETAIL', 'name' VALUE 'RETAIL_PRODUCT_PERFORMANCE_V')
        )
    );
    DBMS_CLOUD_AI.SET_ATTRIBUTE(
        profile_name    => 'INDUSTRY_RETAIL_AGENT',
        attribute_name  => 'additional_instructions',
        attribute_value => 'Schema INDUSTRY_RETAIL contains comprehensive US Retail analytics for the top 20 US retailers (Walmart, Amazon, Costco, Kroger, Home Depot, CVS, Walgreens, Target, Lowes, Albertsons, Apple, Publix, Ahold Delhaize, Aldi, TJX, H-E-B, Dollar General, Best Buy, Ace Hardware, Macys). In RETAIL_FINANCIALS, FISCAL_PERIOD = ''FY'' represents full-year figures and ''Q1''..''Q4'' represent quarterly figures. In RETAIL_PRODUCTS, SELLING_STATUS values are ''TOP_SELLING'', ''STEADY_SELLING'', and ''NOT_SELLING''.'
    );
END;
/
