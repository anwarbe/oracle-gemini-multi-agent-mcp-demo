-- ============================================================================
-- 12_create_healthcare_select_ai_profile.sql
-- Configures an optional Oracle Autonomous AI Database Select AI
-- (DBMS_CLOUD_AI) Profile (`INDUSTRY_HEALTHCARE_AGENT`) targeting schema
-- `INDUSTRY_HEALTHCARE` when deploying Healthcare on Autonomous AI Database 26ai.
--
-- Note:
--   When `INDUSTRY_HEALTHCARE` is hosted on self-managed Oracle 19c on GCE,
--   Select AI (`DBMS_CLOUD_AI`) is not required — conversational SQL runs via
--   Google Cloud MCP Toolbox and the Oracle DB MCP Java Toolkit over Cloud Run
--   Direct VPC Egress.
-- ============================================================================

BEGIN
    DBMS_CLOUD_AI.SET_ATTRIBUTE(
        profile_name    => 'INDUSTRY_HEALTHCARE_AGENT',
        attribute_name  => 'model',
        attribute_value => 'gemini-2.5-flash'
    );
    DBMS_CLOUD_AI.SET_ATTRIBUTE(
        profile_name    => 'INDUSTRY_HEALTHCARE_AGENT',
        attribute_name  => 'max_tokens',
        attribute_value => '8192'
    );
    DBMS_CLOUD_AI.SET_ATTRIBUTE(
        profile_name    => 'INDUSTRY_HEALTHCARE_AGENT',
        attribute_name  => 'max_reasoning_tokens',
        attribute_value => '0'
    );
    DBMS_CLOUD_AI.SET_ATTRIBUTE(
        profile_name    => 'INDUSTRY_HEALTHCARE_AGENT',
        attribute_name  => 'temperature',
        attribute_value => '0'
    );
    DBMS_CLOUD_AI.SET_ATTRIBUTE(
        profile_name    => 'INDUSTRY_HEALTHCARE_AGENT',
        attribute_name  => 'comments',
        attribute_value => 'true'
    );
    DBMS_CLOUD_AI.SET_ATTRIBUTE(
        profile_name    => 'INDUSTRY_HEALTHCARE_AGENT',
        attribute_name  => 'object_list',
        attribute_value => JSON_ARRAY(
            JSON_OBJECT('owner' VALUE 'INDUSTRY_HEALTHCARE', 'name' VALUE 'HEALTHCARE_ORGANIZATIONS'),
            JSON_OBJECT('owner' VALUE 'INDUSTRY_HEALTHCARE', 'name' VALUE 'HEALTHCARE_FINANCIALS'),
            JSON_OBJECT('owner' VALUE 'INDUSTRY_HEALTHCARE', 'name' VALUE 'HEALTHCARE_FACILITIES_LOCATIONS'),
            JSON_OBJECT('owner' VALUE 'INDUSTRY_HEALTHCARE', 'name' VALUE 'HEALTHCARE_EMPLOYEES_DEMOGRAPHICS'),
            JSON_OBJECT('owner' VALUE 'INDUSTRY_HEALTHCARE', 'name' VALUE 'HEALTHCARE_SERVICES_OPERATIONS'),
            JSON_OBJECT('owner' VALUE 'INDUSTRY_HEALTHCARE', 'name' VALUE 'HEALTHCARE_REGIONAL_DEMAND'),
            JSON_OBJECT('owner' VALUE 'INDUSTRY_HEALTHCARE', 'name' VALUE 'HEALTHCARE_BUYERS_PATIENTS_COMMERCIAL'),
            JSON_OBJECT('owner' VALUE 'INDUSTRY_HEALTHCARE', 'name' VALUE 'HEALTHCARE_CAMPAIGNS_CONFERENCES'),
            JSON_OBJECT('owner' VALUE 'INDUSTRY_HEALTHCARE', 'name' VALUE 'HEALTHCARE_ORG_360_SUMMARY_V'),
            JSON_OBJECT('owner' VALUE 'INDUSTRY_HEALTHCARE', 'name' VALUE 'HEALTHCARE_SERVICE_PERFORMANCE_V')
        )
    );
    DBMS_CLOUD_AI.SET_ATTRIBUTE(
        profile_name    => 'INDUSTRY_HEALTHCARE_AGENT',
        attribute_name  => 'additional_instructions',
        attribute_value => 'Schema INDUSTRY_HEALTHCARE contains US Healthcare analytics for the Top 25 US Healthcare Systems & Integrated Delivery Networks (UnitedHealth Group/Optum, HCA Healthcare, Kaiser Permanente, CommonSpirit Health, Ascension Health, Providence, UPMC, Advocate Health, Mayo Clinic, Cleveland Clinic, Tenet Healthcare, Universal Health Services, Trinity Health, Sutter Health, Mass General Brigham, Baylor Scott & White Health, NewYork-Presbyterian, Corewell Health, Intermountain Health, Bon Secours Mercy Health, BJC HealthCare, Penn Medicine, Northwestern Medicine, Cedars-Sinai, Stanford Health Care). In HEALTHCARE_FINANCIALS, FISCAL_PERIOD = ''FY'' represents full-year figures and ''Q1''..''Q4'' represent quarterly figures. In HEALTHCARE_SERVICES_OPERATIONS, SELLING_STATUS values are ''TOP_SELLING'', ''STEADY_SELLING'', and ''NOT_SELLING''.'
    );
END;
/
