# Oracle AI Database Agent (Marketplace) Setup & Integration Guide

This guide documents the step-by-step configuration of the **Oracle AI Database Agent** from Google Cloud Marketplace ([`oracle-public-488519/oracle-ai-db-agent`](https://console.cloud.google.com/marketplace/product/oracle-public-488519/oracle-ai-db-agent)) and explains how it coexists with the **ADK 2.0 Multi-Industry Coordinator** inside **Gemini Enterprise**.

> [!IMPORTANT]
> **Immutable Marketplace Agent Rule**:
> The **Oracle AI Database Agent** is built and hosted by Oracle Corporation (`https://dataaccess.adb.<oci-region>.oraclecloudapps.com/adb/a2a/v1/agents/oracle_ai_database_agent`). It cannot be modified in code and follows Oracle's 4-step OAuth 2.0 + Select AI setup workflow below.

---

## Step 1: Enable the A2A Server Tag on Oracle Autonomous AI Database

1. Open **Google Cloud Console → Oracle Database@Google Cloud → Autonomous Database**, select your Autonomous AI Database 26ai instance, and open the **OCI Console URL**.
2. In the OCI Console, open the **Tags** tab and add the following **Free-form tag**:
   - **Tag Key**: `adb$feature`
   - **Tag Value**: `{"name":"a2a_server","enable":true}`
3. Save the tag to activate the managed A2A endpoint on Oracle's ORDS gateway.

---

## Step 2: Generate OAuth 2.0 Confidential Client Credentials

Run the helper script included in this repository (pass your Autonomous Database OCID explicitly):
```bash
./scripts/configure_oracle_a2a_oauth.sh "<YOUR_AUTONOMOUS_DATABASE_OCID>"
```
Under the hood, this executes Oracle's two-step registration:
1. Obtains a short-lived OCI IAM database token via `oci iam db-token get` (`~/.oci/db-token/token`).
2. Sends a `POST` request to:
   ```text
   https://dataaccess.adb.<oci-region>.oraclecloudapps.com/adb/auth/v1/connect/databases/{database-ocid}/register
   ```
   with payload:
   ```json
   {
     "client_name": "Autonomous Database A2A Confidential Client",
     "redirect_uris": [
       "https://vertexaisearch.cloud.google.com/oauth-redirect"
     ]
   }
   ```
3. Store the returned `client_id` and `client_secret` securely in Google Cloud Secret Manager (never commit them to Git).

---

## Step 3: Provision Schemas, Configure Select AI Profiles & Install Oracle Agent Wrappers

1. Provision least-privilege Schema Owners and `*_APP` Data Workers and load your selected industry domain(s):
   ```bash
   export ORACLE_ADMIN_PASSWORD='<your_admin_password>'
   .venv/bin/python scripts/provision_oracle_schemas.py --domain all
   .venv/bin/python data/load_into_oracle.py --domain all
   ```
2. Configure the Select AI profile for your target Autonomous DB schema (`INDUSTRY_BANKING`, `SPORTS_NFL`, `INDUSTRY_RETAIL`, or `INDUSTRY_HEALTHCARE`) and enable ORDS:
   ```sql
   -- Pick the Select AI profile script(s) for your target schema(s):
   @sql/02_create_select_ai_profile.sql              -- SPORTS_NFL_AGENT
   @sql/06_create_retail_select_ai_profile.sql       -- INDUSTRY_RETAIL_AGENT (optional on ADB)
   @sql/09_create_banking_select_ai_profile.sql      -- INDUSTRY_BANKING_AGENT
   @sql/12_create_healthcare_select_ai_profile.sql   -- INDUSTRY_HEALTHCARE_AGENT (optional on ADB)
   @sql/03_install_marketplace_agent_wrappers.sql
   ```
   > [!IMPORTANT]
   > **Select AI Profile Best Practices for A2A**:
   > Always configure `model => 'gemini-2.5-flash'`, `max_tokens => '8192'`, `max_reasoning_tokens => '0'`, `temperature => '0'`, `comments => 'true'`, and domain `additional_instructions`.
   > Without `max_tokens = 8192` and `max_reasoning_tokens = 0`, Oracle `DBMS_CLOUD_AI` may hit token-budget exhaustion (`ORA-20000: Finish reason: MAX_TOKENS`) or A2A gateway timeouts during multi-turn tool calls.
3. Clone Oracle's official sample repository and run Oracle's tool and agent installers:
   ```bash
   git clone https://github.com/oracle-devrel/oracle-autonomous-database-samples.git
   cd oracle-autonomous-database-samples/google-gemini-marketplace-agents/oracle_ai_database_agent
   ```
   In SQL*Plus / SQLcl / Database Actions connected to your Autonomous Database:
   ```sql
   @oracle_ai_database_agent_tool.sql
   -- Enter schema_name:     INDUSTRY_BANKING (or SPORTS_NFL / INDUSTRY_RETAIL / INDUSTRY_HEALTHCARE)
   -- Enter ai_profile_name: INDUSTRY_BANKING_AGENT (or matching *_AGENT profile)

   @oracle_ai_database_agent.sql
   -- Enter schema_name:     same schema_name
   -- Enter ai_profile_name: same ai_profile_name
   ```

---

## Step 4: Configure in Gemini Enterprise

In **Google Cloud Console → Gemini Enterprise → Apps → `<YOUR_GE_APP_ID>` → Agents**:
- Configure your Marketplace **Oracle AI Database Agent** instance with:
  - **Client ID / Client Secret**: From Step 2
  - **Authorization URL**: `https://dataaccess.adb.<oci-region>.oraclecloudapps.com/adb/auth/v1/connect/authorize`
  - **Token URL**: `https://dataaccess.adb.<oci-region>.oraclecloudapps.com/adb/auth/v1/connect/token`
- When a user interacts with the agent in Gemini Enterprise, they sign in with their own Oracle Database credentials via OAuth 2.0 + PKCE, ensuring every query executes under their authorized schema permissions.
