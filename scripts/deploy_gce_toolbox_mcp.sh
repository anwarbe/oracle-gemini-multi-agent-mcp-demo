#!/usr/bin/env bash
# ============================================================================
# deploy_gce_toolbox_mcp.sh
# Deploys Google Cloud MCP Toolbox for Databases to Cloud Run with Direct VPC
# Egress so Vertex AI Agent Engine can securely query private-VPC Oracle
# Database instances (e.g., Oracle 19c on GCE and Oracle BaseDB 26ai) with zero
# public SQL*Net exposure.
#
# Required Environment Variables:
#   GOOGLE_CLOUD_PROJECT        - Target Google Cloud Project ID
#   GOOGLE_CLOUD_PROJECT_NUMBER - Target Google Cloud Project Number
#
# Optional Overrides:
#   GOOGLE_CLOUD_LOCATION            (default: us-east4)
#   CLOUD_RUN_TOOLBOX_SERVICE_NAME   (default: oracle-gce-toolbox-mcp)
#   TOOLBOX_TOOLS_YAML_SECRET        (default: oracle-gce-toolbox-tools-yaml)
#   ORACLE_RETAIL_PASSWORD_SECRET    (default: oracle-retail-app-password)
#   ORACLE_HEALTHCARE_PASSWORD_SECRET (default: oracle-healthcare-app-password)
#   CLOUD_RUN_RUNTIME_SA             (recommended: dedicated least-privilege SA)
# ============================================================================
set -euo pipefail

# --- Section 1: Resolve & Validate Deployment Configuration ---
PROJECT_ID="${GOOGLE_CLOUD_PROJECT:?Set GOOGLE_CLOUD_PROJECT before running this script}"
PROJECT_NUMBER="${GOOGLE_CLOUD_PROJECT_NUMBER:?Set GOOGLE_CLOUD_PROJECT_NUMBER before running this script}"
REGION="${GOOGLE_CLOUD_LOCATION:-us-east4}"
SERVICE_NAME="${CLOUD_RUN_TOOLBOX_SERVICE_NAME:-oracle-gce-toolbox-mcp}"
TOOLS_SECRET="${TOOLBOX_TOOLS_YAML_SECRET:-oracle-gce-toolbox-tools-yaml}"
RETAIL_PASSWORD_SECRET="${ORACLE_RETAIL_PASSWORD_SECRET:-oracle-retail-app-password}"
HEALTHCARE_PASSWORD_SECRET="${ORACLE_HEALTHCARE_PASSWORD_SECRET:-oracle-healthcare-app-password}"

# Production best practice: pass a dedicated least-privilege runtime SA via CLOUD_RUN_RUNTIME_SA
RUNTIME_SA="${CLOUD_RUN_RUNTIME_SA:-${PROJECT_NUMBER}-compute@developer.gserviceaccount.com}"
AGENT_ENGINE_SA="service-${PROJECT_NUMBER}@gcp-sa-aiplatform-re.iam.gserviceaccount.com"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
TOOLS_YAML_PATH="${REPO_ROOT}/deploy/toolbox_gce/tools.yaml"

# --- Section 2: Publish `tools.yaml` to Secret Manager ---
echo "[1/4] Creating/updating Secret Manager secret '${TOOLS_SECRET}'..."
if ! gcloud secrets describe "${TOOLS_SECRET}" --project="${PROJECT_ID}" >/dev/null 2>&1; then
  gcloud secrets create "${TOOLS_SECRET}" \
    --project="${PROJECT_ID}" \
    --replication-policy="automatic"
fi
gcloud secrets versions add "${TOOLS_SECRET}" \
  --project="${PROJECT_ID}" \
  --data-file="${TOOLS_YAML_PATH}"

# --- Section 3: Grant Least-Privilege Secret Manager Access ---
echo "[2/4] Granting Secret Manager accessor permissions to runtime service accounts..."
for SECRET_NAME in "${TOOLS_SECRET}" "${RETAIL_PASSWORD_SECRET}" "${HEALTHCARE_PASSWORD_SECRET}"; do
  if gcloud secrets describe "${SECRET_NAME}" --project="${PROJECT_ID}" >/dev/null 2>&1; then
    for SA in "${RUNTIME_SA}" "${AGENT_ENGINE_SA}"; do
      gcloud secrets add-iam-policy-binding "${SECRET_NAME}" \
        --project="${PROJECT_ID}" \
        --member="serviceAccount:${SA}" \
        --role="roles/secretmanager.secretAccessor" \
        --quiet >/dev/null
    done
  else
    echo "  [NOTE] Secret '${SECRET_NAME}' not created yet — create it in Secret Manager before invoking the service."
  fi
done

# --- Section 4: Deploy Cloud Run Service with Direct VPC Egress ---
echo "[3/4] Deploying '${SERVICE_NAME}' to Cloud Run (${REGION}) with Direct VPC Egress..."
gcloud run services replace "${REPO_ROOT}/deploy/toolbox_gce/cloudrun_service.yaml" \
  --project="${PROJECT_ID}" \
  --region="${REGION}"

# --- Section 5: Restrict Invocation to Authorized Service Accounts (IAM OIDC) ---
echo "[4/4] Granting Cloud Run Invoker role to Vertex AI Agent Engine & runtime SAs..."
for SA in "${AGENT_ENGINE_SA}" "${RUNTIME_SA}"; do
  gcloud run services add-iam-policy-binding "${SERVICE_NAME}" \
    --project="${PROJECT_ID}" \
    --region="${REGION}" \
    --member="serviceAccount:${SA}" \
    --role="roles/run.invoker" \
    --quiet >/dev/null
done

SERVICE_URL="$(gcloud run services describe "${SERVICE_NAME}" --project="${PROJECT_ID}" --region="${REGION}" --format="value(status.url)")"
echo "Deployed ${SERVICE_NAME}: ${SERVICE_URL}"
