#!/usr/bin/env bash
# ============================================================================
# register_in_gemini_enterprise.sh
# Registers or updates the deployed ADK 2.0 Multi-Industry Coordinator Agent
# inside a Gemini Enterprise application, including `agentInvocationSpec`
# (automatic routing in NORMAL chat mode) and `default_assistant` instructions.
#
# Required Environment Variables:
#   GOOGLE_CLOUD_PROJECT        - Target Google Cloud Project ID
#   GOOGLE_CLOUD_PROJECT_NUMBER - Target Google Cloud Project Number
#   GEMINI_ENTERPRISE_APP_ID    - Target Gemini Enterprise App ID
#
# Optional Environment Variables:
#   GEMINI_ENTERPRISE_LOCATION      (default: global)
#   GEMINI_ENTERPRISE_SHARING_SCOPE (default: ALL_USERS — restrict per org policy)
#   ORACLE_ADB_INSTANCE_ID          (default: oracle-adb-26ai)
#   ORACLE_BASEDB_INSTANCE_ID       (default: oracle-basedb-26ai)
#   ORACLE_BASEDB_PDB               (default: BASEDB_PDB1)
#   ORACLE_GCE_INSTANCE_ID          (default: oracle-gce-vm)
#
# Usage:
#   ./scripts/register_in_gemini_enterprise.sh \
#     projects/<PROJECT_NUMBER>/locations/<REGION>/reasoningEngines/<ENGINE_ID>
# ============================================================================
set -euo pipefail

# --- Section 1: Validate Required Inputs & Environment ---
PROJECT_ID="${GOOGLE_CLOUD_PROJECT:?Set GOOGLE_CLOUD_PROJECT before running this script}"
PROJECT_NUMBER="${GOOGLE_CLOUD_PROJECT_NUMBER:?Set GOOGLE_CLOUD_PROJECT_NUMBER before running this script}"
GE_APP_ID="${GEMINI_ENTERPRISE_APP_ID:?Set GEMINI_ENTERPRISE_APP_ID before running this script}"
GE_LOCATION="${GEMINI_ENTERPRISE_LOCATION:-global}"
SHARING_SCOPE="${GEMINI_ENTERPRISE_SHARING_SCOPE:-ALL_USERS}"

ADB_INST="${ORACLE_ADB_INSTANCE_ID:-oracle-adb-26ai}"
BASEDB_INST="${ORACLE_BASEDB_INSTANCE_ID:-oracle-basedb-26ai}"
BASEDB_PDB="${ORACLE_BASEDB_PDB:-BASEDB_PDB1}"
GCE_INST="${ORACLE_GCE_INSTANCE_ID:-oracle-gce-vm}"

REASONING_ENGINE_RESOURCE="${1:-}"

if [[ -z "${REASONING_ENGINE_RESOURCE}" ]]; then
  echo "Usage: $0 <REASONING_ENGINE_RESOURCE_NAME>"
  echo "Example: $0 projects/123456789012/locations/us-east4/reasoningEngines/1234567890123456789"
  exit 1
fi

ASSISTANT_ENDPOINT="https://discoveryengine.googleapis.com/v1alpha/projects/${PROJECT_NUMBER}/locations/${GE_LOCATION}/collections/default_collection/engines/${GE_APP_ID}/assistants/default_assistant"
ENDPOINT="${ASSISTANT_ENDPOINT}/agents"

INVOCATION_DESC="Automatically invoke this agent for ANY question, database topology/MCP status check, benchmark, SQL query, data update, or chart visualization involving: (1) US Retail Industry on Oracle AI Database 26ai Base Database / BaseDB (instance ${BASEDB_INST}, pluggable database ${BASEDB_PDB}, schema INDUSTRY_RETAIL via connection profile oracle_basedb_26ai_retail_app: Top 20 US Retailers; company financials, revenue, debt, store counts/locations, employee demographics/salaries, top-selling/not-selling products, regional demand, buyer types, marketing campaigns, annual sales frequency), (2) US Banking Industry on Oracle Autonomous AI Database 26ai (instance ${ADB_INST}, schema INDUSTRY_BANKING via Oracle ORDS HTTPS MCP: Top 50 US Banks; bank history, founders, financials, assets, deposits, city branch locations, employees, average salaries, banking products & services, client segments), (3) US Healthcare Industry on Oracle Database 19c on GCE VM (instance ${GCE_INST}, PDB, schema INDUSTRY_HEALTHCARE via Cloud Run MCP Toolbox & Oracle DB MCP Java Toolkit: Top 25 US Healthcare Systems & Hospital Networks), (4) NFL Football Analytics on Oracle Autonomous AI Database 26ai (instance ${ADB_INST}, schema SPORTS_NFL via Google Cloud Managed Oracle MCP: 2006-2025 teams, games, scores, players, coaches, draft picks, stadiums), or (5) ANY question about active Oracle database topologies, custom Oracle schemas, and MCP mechanisms."

echo "Registering/Updating ADK 2.0 Coordinator in Gemini Enterprise App '${GE_APP_ID}'..."

ACCESS_TOKEN="$(gcloud auth print-access-token)"

# --- Section 2: Configure `default_assistant` Routing Instructions ---
echo "Updating default_assistant systemInstruction on '${GE_APP_ID}'..."
python3 -c '
import json, sys, urllib.request

assistant_url = sys.argv[1]
project_id = sys.argv[2]
token = sys.argv[3]
adb_inst, basedb_inst, basedb_pdb, gce_inst = sys.argv[4:8]

sys_inst = (
    "ARCHITECTURE & ROUTING RULES: "
    "(1) NEVER transfer Oracle database, schema, SQL, or MCP questions to file_and_coding_agent, "
    "and NEVER use Web Search for internal Oracle database instance names. "
    "(2) If the specialist agent Gemini & Oracle Multi-Industry Coordinator is available in your tools, "
    "delegate to it immediately. "
    f"(3) Active 3-Topology x 5-MCP Matrix: INDUSTRY_RETAIL runs on Oracle AI Database 26ai BaseDB "
    f"({basedb_inst} / {basedb_pdb}, Custom Python FastMCP); INDUSTRY_BANKING runs on Oracle Autonomous AI Database 26ai "
    f"({adb_inst}, Oracle ORDS HTTPS MCP); SPORTS_NFL runs on Oracle Autonomous AI Database 26ai "
    f"({adb_inst}, Google Cloud Managed Oracle DB MCP); INDUSTRY_HEALTHCARE runs on Oracle Database 19c on GCE "
    f"({gce_inst} / PDB, Cloud Run MCP Toolbox + Oracle DB MCP Java Toolkit)."
)

payload = {"generationConfig": {"systemInstruction": {"additionalSystemInstruction": sys_inst}}}
req = urllib.request.Request(
    f"{assistant_url}?updateMask=generationConfig",
    data=json.dumps(payload).encode("utf-8"),
    headers={
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "X-Goog-User-Project": project_id,
    },
    method="PATCH",
)
with urllib.request.urlopen(req) as resp:
    print(json.dumps(json.loads(resp.read().decode("utf-8")), indent=2))
' "${ASSISTANT_ENDPOINT}" "${PROJECT_ID}" "${ACCESS_TOKEN}" "${ADB_INST}" "${BASEDB_INST}" "${BASEDB_PDB}" "${GCE_INST}"

# --- Section 3: Upsert ADK Agent Registration in Gemini Enterprise ---
EXISTING_AGENT="$(curl -sS -H "Authorization: Bearer ${ACCESS_TOKEN}" -H "X-Goog-User-Project: ${PROJECT_ID}" "${ENDPOINT}" | python3 -c "
import json, sys
data = json.load(sys.stdin)
target = sys.argv[1]
for a in data.get('agents', []):
    re_name = a.get('adkAgentDefinition', {}).get('provisionedReasoningEngine', {}).get('reasoningEngine', '')
    if re_name == target or target.split('/')[-1] in re_name:
        print(json.dumps(a, indent=2))
        sys.exit(0)
" "${REASONING_ENGINE_RESOURCE}" || true)"

AGENT_DESC="ADK 2.0 Multi-Industry Coordinator across 3 Live Oracle Database Topologies on Google Cloud — Oracle AI Database 26ai Base Database (${BASEDB_INST} / ${BASEDB_PDB} for INDUSTRY_RETAIL), Oracle Autonomous AI Database 26ai (${ADB_INST} for INDUSTRY_BANKING and SPORTS_NFL), and Oracle Database 19c on GCE (${GCE_INST} / PDB for INDUSTRY_HEALTHCARE) — across all 5 live MCP mechanisms with A2UI v0.9 Visualizations and Governed DML CRUD."

if [[ -n "${EXISTING_AGENT}" ]]; then
  AGENT_RESOURCE_NAME="$(echo "${EXISTING_AGENT}" | python3 -c "import json,sys; print(json.load(sys.stdin)['name'])")"
  echo "Updating existing Agent '${AGENT_RESOURCE_NAME}' (including agentInvocationSpec)..."
  python3 -c '
import json, sys, urllib.request

agent_name, re_res, inv_desc, agent_desc, project_id, token = sys.argv[1:7]

url = f"https://discoveryengine.googleapis.com/v1alpha/{agent_name}?updateMask=displayName,description,adkAgentDefinition.toolSettings,agentInvocationSpec"
payload = {
    "displayName": "Gemini & Oracle Multi-Industry Coordinator (Retail, Banking, Healthcare, Sports NFL)",
    "description": agent_desc,
    "adkAgentDefinition": {
        "provisionedReasoningEngine": {"reasoningEngine": re_res},
        "toolSettings": {"toolDescription": inv_desc},
    },
    "agentInvocationSpec": {
        "description": inv_desc,
        "invocationMode": "AUTOMATIC",
    },
}
req = urllib.request.Request(
    url,
    data=json.dumps(payload).encode("utf-8"),
    headers={
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "X-Goog-User-Project": project_id,
    },
    method="PATCH",
)
with urllib.request.urlopen(req) as resp:
    print(json.dumps(json.loads(resp.read().decode("utf-8")), indent=2))
' "${AGENT_RESOURCE_NAME}" "${REASONING_ENGINE_RESOURCE}" "${INVOCATION_DESC}" "${AGENT_DESC}" "${PROJECT_ID}" "${ACCESS_TOKEN}"
  echo "Verify at: https://console.cloud.google.com/gemini-enterprise/apps?project=${PROJECT_ID}"
  exit 0
fi

python3 -c '
import json, sys, urllib.request

endpoint, re_res, inv_desc, agent_desc, project_id, token, sharing_scope = sys.argv[1:8]

payload = {
    "displayName": "Gemini & Oracle Multi-Industry Coordinator (Retail, Banking, Healthcare, Sports NFL)",
    "description": agent_desc,
    "adkAgentDefinition": {
        "provisionedReasoningEngine": {"reasoningEngine": re_res},
        "toolSettings": {"toolDescription": inv_desc},
    },
    "sharingConfig": {"scope": sharing_scope},
    "agentInvocationSpec": {
        "description": inv_desc,
        "invocationMode": "AUTOMATIC",
    },
}
req = urllib.request.Request(
    endpoint,
    data=json.dumps(payload).encode("utf-8"),
    headers={
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "X-Goog-User-Project": project_id,
    },
    method="POST",
)
with urllib.request.urlopen(req) as resp:
    print(json.dumps(json.loads(resp.read().decode("utf-8")), indent=2))
' "${ENDPOINT}" "${REASONING_ENGINE_RESOURCE}" "${INVOCATION_DESC}" "${AGENT_DESC}" "${PROJECT_ID}" "${ACCESS_TOKEN}" "${SHARING_SCOPE}"
echo "Verify at: https://console.cloud.google.com/gemini-enterprise/apps?project=${PROJECT_ID}"
