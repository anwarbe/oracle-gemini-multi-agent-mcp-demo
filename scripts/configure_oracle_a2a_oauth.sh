#!/usr/bin/env bash
# ============================================================================
# configure_oracle_a2a_oauth.sh
# Automates the Oracle AI Database Agent (Marketplace) OAuth 2.0 Client
# Registration per Oracle's "Oracle AI Database Agent via Google Private Offer"
# documentation.
#
# Usage:
#   ./scripts/configure_oracle_a2a_oauth.sh <AUTONOMOUS_DATABASE_OCID>
#
# Security Notes:
#   - Never commit the returned client_id or client_secret to version control.
#   - Store OAuth credentials in Google Cloud Secret Manager or the Gemini
#     Enterprise Authorization Resource UI.
# ============================================================================
set -euo pipefail

# --- Section 1: Validate Required Inputs & HTTPS Endpoint ---
DATABASE_OCID="${1:-${ORACLE_ADB_OCID:-}}"
ORDS_BASE_URL="${ORACLE_ORDS_BASE_URL:-https://dataaccess.adb.us-ashburn-1.oraclecloudapps.com/adb}"

if [[ -z "${DATABASE_OCID}" ]]; then
  echo "Usage: $0 <AUTONOMOUS_DATABASE_OCID>"
  echo "  Or set ORACLE_ADB_OCID in your environment."
  echo "Example: $0 ocid1.autonomousdatabase.oc1.<region>.<unique-id>"
  exit 1
fi

if [[ "${ORDS_BASE_URL}" != https://* ]]; then
  echo "[ERROR] ORACLE_ORDS_BASE_URL must use HTTPS (got: ${ORDS_BASE_URL})"
  exit 1
fi

echo "============================================================================"
echo "Oracle AI Database Agent (Marketplace) OAuth 2.0 Client Registration Helper"
echo "Target Autonomous Database OCID: ${DATABASE_OCID}"
echo "============================================================================"

if ! command -v oci >/dev/null 2>&1; then
  echo "[ERROR] OCI CLI ('oci') is not installed. Install OCI CLI and run 'oci setup config' first."
  exit 1
fi

# --- Section 2: Obtain Short-Lived OCI IAM DB Token ---
echo "[Step 1/2] Requesting OCI IAM DB token via 'oci iam db-token get'..."
oci iam db-token get

TOKEN_FILE="${HOME}/.oci/db-token/token"
if [[ ! -f "${TOKEN_FILE}" ]]; then
  echo "[ERROR] Expected token file not found at ${TOKEN_FILE}"
  exit 1
fi

BEARER_TOKEN="$(tr -d '\n\r' < "${TOKEN_FILE}")"

# --- Section 3: Register Confidential OAuth 2.0 Client for Gemini Enterprise ---
echo "[Step 2/2] Registering Confidential OAuth 2.0 Client for Gemini Enterprise redirect..."
curl -sS -X POST "${ORDS_BASE_URL}/auth/v1/connect/databases/${DATABASE_OCID}/register" \
  -H "Authorization: Bearer ${BEARER_TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{
    "client_name": "Autonomous Database A2A Confidential Client",
    "redirect_uris": [
      "https://vertexaisearch.cloud.google.com/oauth-redirect"
    ]
  }' | python3 -m json.tool

echo ""
echo "Store the returned 'client_id' and 'client_secret' securely in Secret Manager"
echo "and paste them into the Gemini Enterprise 'Oracle AI Database Agent' card under:"
echo "  - Authorization URL : ${ORDS_BASE_URL}/auth/v1/connect/authorize"
echo "  - Token URL         : ${ORDS_BASE_URL}/auth/v1/connect/token"
