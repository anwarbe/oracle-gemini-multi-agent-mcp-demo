-- ============================================================================
-- 09_create_banking_select_ai_profile.sql
-- Configures Oracle Autonomous AI Database Select AI (DBMS_CLOUD_AI) Profile
-- (`INDUSTRY_BANKING_AGENT`) targeting schema `INDUSTRY_BANKING`
-- so the Marketplace Oracle AI Database Agent and INDUSTRY_BANKING_APP can query all
-- BANKING_* tables via natural language.
-- ============================================================================

BEGIN
    DBMS_CLOUD_AI.SET_ATTRIBUTE(
        profile_name    => 'INDUSTRY_BANKING_AGENT',
        attribute_name  => 'model',
        attribute_value => 'gemini-2.5-flash'
    );
    DBMS_CLOUD_AI.SET_ATTRIBUTE(
        profile_name    => 'INDUSTRY_BANKING_AGENT',
        attribute_name  => 'max_tokens',
        attribute_value => '8192'
    );
    DBMS_CLOUD_AI.SET_ATTRIBUTE(
        profile_name    => 'INDUSTRY_BANKING_AGENT',
        attribute_name  => 'max_reasoning_tokens',
        attribute_value => '0'
    );
    DBMS_CLOUD_AI.SET_ATTRIBUTE(
        profile_name    => 'INDUSTRY_BANKING_AGENT',
        attribute_name  => 'temperature',
        attribute_value => '0'
    );
    DBMS_CLOUD_AI.SET_ATTRIBUTE(
        profile_name    => 'INDUSTRY_BANKING_AGENT',
        attribute_name  => 'comments',
        attribute_value => 'true'
    );
    DBMS_CLOUD_AI.SET_ATTRIBUTE(
        profile_name    => 'INDUSTRY_BANKING_AGENT',
        attribute_name  => 'object_list',
        attribute_value => JSON_ARRAY(
            JSON_OBJECT('owner' VALUE 'INDUSTRY_BANKING', 'name' VALUE 'BANKING_INSTITUTIONS'),
            JSON_OBJECT('owner' VALUE 'INDUSTRY_BANKING', 'name' VALUE 'BANKING_HISTORY_MILESTONES'),
            JSON_OBJECT('owner' VALUE 'INDUSTRY_BANKING', 'name' VALUE 'BANKING_FINANCIALS'),
            JSON_OBJECT('owner' VALUE 'INDUSTRY_BANKING', 'name' VALUE 'BANKING_LOCATIONS_CITIES'),
            JSON_OBJECT('owner' VALUE 'INDUSTRY_BANKING', 'name' VALUE 'BANKING_EMPLOYEES_SALARIES'),
            JSON_OBJECT('owner' VALUE 'INDUSTRY_BANKING', 'name' VALUE 'BANKING_PRODUCTS_SERVICES'),
            JSON_OBJECT('owner' VALUE 'INDUSTRY_BANKING', 'name' VALUE 'BANKING_CLIENT_SEGMENTS'),
            JSON_OBJECT('owner' VALUE 'INDUSTRY_BANKING', 'name' VALUE 'BANKING_INSTITUTION_360_V'),
            JSON_OBJECT('owner' VALUE 'INDUSTRY_BANKING', 'name' VALUE 'BANKING_PRODUCT_PORTFOLIO_V')
        )
    );
    DBMS_CLOUD_AI.SET_ATTRIBUTE(
        profile_name    => 'INDUSTRY_BANKING_AGENT',
        attribute_name  => 'additional_instructions',
        attribute_value => 'Schema INDUSTRY_BANKING contains comprehensive US Banking analytics for the Top 50 Banks in the United States (JPMorgan Chase, Bank of America, Citigroup, Wells Fargo, Goldman Sachs, Morgan Stanley, U.S. Bancorp, PNC, Truist, Capital One, TD Bank, BNY Mellon, State Street, Citizens, First Citizens, Fifth Third, M&T Bank, Ally, KeyCorp, Huntington, and 30 more). In BANKING_FINANCIALS, FISCAL_PERIOD = ''FY'' represents full-year figures and ''Q1''..''Q4'' represent quarterly figures.'
    );
END;
/
