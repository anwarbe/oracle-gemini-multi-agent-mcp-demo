---
name: oracle-marketplace-a2a-auth
description: >
  Configuration, OAuth 2.0 authentication, and A2A v0.3.0 invocation guide for Oracle's
  immutable Marketplace "Oracle AI Database Agent" (`oracle-public-488519/oracle-ai-db-agent`)
  in Gemini Enterprise across all supported enterprise schemas (`INDUSTRY_RETAIL`,
  `INDUSTRY_BANKING`, `INDUSTRY_HEALTHCARE`, `SPORTS_NFL`, and custom schemas).
---

# Oracle AI Database Agent (Marketplace) A2A & OAuth 2.0 Skill

## 1. Immutable Architecture Rules
- The **Oracle AI Database Agent** (`https://console.cloud.google.com/marketplace/product/oracle-public-488519/oracle-ai-db-agent`) is built and hosted by Oracle Corporation (`https://dataaccess.adb.<oci-region>.oraclecloudapps.com/adb/a2a/v1/agents/oracle_ai_database_agent`).
- It **cannot be modified or customized in code**; its installation strictly follows Oracle's Private Offer v1.1 guide.

## 2. Exact 4-Step Oracle Installation & OAuth 2.0 Configuration
1. **Enable A2A Server Tag on Oracle Autonomous AI Database**:
   - In OCI Console, add Free-form tag:
     - Key: `adb$feature`
     - Value: `{"name":"a2a_server","enable":true}`
2. **Generate OAuth 2.0 Client Credentials**:
   - Run `./scripts/configure_oracle_a2a_oauth.sh <your-autonomous-database-ocid>` (or call `POST https://dataaccess.adb.<oci-region>.oraclecloudapps.com/adb/auth/v1/connect/databases/{database-ocid}/register` with Bearer token from `oci iam db-token get` and redirect URI `https://vertexaisearch.cloud.google.com/oauth-redirect`).
   - Store the generated Client ID and Client Secret in Google Cloud Secret Manager — never commit them to Git.
3. **Install Database-Side SQL Objects (`sql/03_install_marketplace_agent_wrappers.sql` & Select AI Profiles)**:
   - Configure the Select AI profile for your target schema (`sql/02_create_select_ai_profile.sql`, `sql/06_create_retail_select_ai_profile.sql`, `sql/09_create_banking_select_ai_profile.sql`, or `sql/12_create_healthcare_select_ai_profile.sql`) with `model = 'gemini-2.5-flash'`, `max_tokens = '8192'`, `max_reasoning_tokens = '0'`, `temperature = '0'`, `comments = 'true'`, and domain `additional_instructions`.
   - Enable ORDS (`ORDS.ENABLE_SCHEMA`) and run `@oracle_ai_database_agent_tool.sql` and `@oracle_ai_database_agent.sql` from `https://github.com/oracle-devrel/oracle-autonomous-database-samples.git` (`google-gemini-marketplace-agents/oracle_ai_database_agent`).
4. **Register in Gemini Enterprise (`GEMINI_ENTERPRISE_APP_ID`)**:
   - Authorization URL: `https://dataaccess.adb.<oci-region>.oraclecloudapps.com/adb/auth/v1/connect/authorize`
   - Token URL: `https://dataaccess.adb.<oci-region>.oraclecloudapps.com/adb/auth/v1/connect/token`
