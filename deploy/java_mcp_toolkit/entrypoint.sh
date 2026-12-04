#!/bin/sh
# ============================================================================
# deploy/java_mcp_toolkit/entrypoint.sh
# Runtime Entrypoint for Oracle DB MCP Java Toolkit (HTTPS + Bearer Auth)
# ============================================================================
# Security Controls:
#   1. Generates a fresh ephemeral RSA-2048 PKCS#12 keystore inside the pod
#      with a random 192-bit password (no static certs baked into the image).
#   2. Fails closed if `ORACLE_DB_URL`, `ORACLE_HEALTHCARE_APP_PASSWORD` (or
#      `ORACLE_DB_PASSWORD`), or `ORACLE_DB_TOOLKIT_AUTH_TOKEN` is missing.
#   3. Enforces `-DuserAuth.enabled=true` and a strict read-only tool allowlist
#      (`read-query,db-ping,explain-plan`) by default.
# ============================================================================
set -eu

# --- Section 1: Ephemeral Per-Container TLS Keystore Generation ---
HTTPS_PORT="${PORT:-8443}"
KEYSTORE_PATH="/tmp/toolkit-keystore.p12"

if [ -z "${KEYSTORE_PASSWORD:-}" ]; then
  KEYSTORE_PASSWORD="$(head -c 24 /dev/urandom | od -An -tx1 | tr -d ' \n')"
fi

rm -f "${KEYSTORE_PATH}"
keytool -genkeypair \
  -alias mcp-toolkit \
  -keyalg RSA \
  -keysize 2048 \
  -storetype PKCS12 \
  -keystore "${KEYSTORE_PATH}" \
  -storepass "${KEYSTORE_PASSWORD}" \
  -keypass "${KEYSTORE_PASSWORD}" \
  -dname "CN=localhost,OU=OracleDBMCPToolkit,O=OracleOnGCP" \
  -validity 365 \
  >/dev/null 2>&1
chmod 0600 "${KEYSTORE_PATH}"

# --- Section 2: Mandatory Runtime Configuration & Secret Checks ---
DB_URL="${ORACLE_DB_URL:-}"
DB_USER="${ORACLE_DB_USER:-INDUSTRY_HEALTHCARE_APP}"
DB_PASSWORD="${ORACLE_DB_PASSWORD:-${ORACLE_HEALTHCARE_APP_PASSWORD:-}}"

if [ -z "${DB_URL}" ]; then
  echo "ERROR: ORACLE_DB_URL is required (e.g., jdbc:oracle:thin:@//192.0.2.20:1521/pdb)." >&2
  exit 1
fi

if [ -z "${DB_PASSWORD}" ]; then
  echo "ERROR: ORACLE_DB_PASSWORD (or ORACLE_HEALTHCARE_APP_PASSWORD) is required." >&2
  exit 1
fi

if [ -z "${ORACLE_DB_TOOLKIT_AUTH_TOKEN:-}" ]; then
  echo "ERROR: ORACLE_DB_TOOLKIT_AUTH_TOKEN is required when -DuserAuth.enabled=true." >&2
  exit 1
fi

# --- Section 3: Launch Oracle DB MCP Java Toolkit (Non-Root, Read-Only Allowlist) ---
exec java \
  -XX:+UseContainerSupport \
  -XX:MaxRAMPercentage=75.0 \
  -Djava.io.tmpdir=/tmp \
  -Dnetwork.transport=http \
  -Dnetwork.https.port="${HTTPS_PORT}" \
  -Dnetwork.https.certificatePath="${KEYSTORE_PATH}" \
  -Dnetwork.https.certificatePassword="${KEYSTORE_PASSWORD}" \
  -Ddatabase.url="${DB_URL}" \
  -Ddatabase.user="${DB_USER}" \
  -Ddatabase.password="${DB_PASSWORD}" \
  -DtoolSelection.enabled="${ORACLE_TOOLKIT_ENABLED_TOOLS:-read-query,db-ping,explain-plan}" \
  -DuserAuth.enabled=true \
  -jar /app/oracle-db-mcp-toolkit.jar
