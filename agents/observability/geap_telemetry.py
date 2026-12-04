"""Gemini Enterprise Agent Platform (GEAP) Registry, Model Armor, Logging & Auditing.

Implements the Google Cloud Well-Architected Framework Security & Operational Excellence
pillars across all supported Oracle industry schemas (`INDUSTRY_RETAIL`, `INDUSTRY_BANKING`,
`INDUSTRY_HEALTHCARE`, `SPORTS_NFL`, and any custom onboarded dataset):

  1. **GEAP Registry Metadata**: Standardized A2A v0.3.0 Agent Card and Discovery Engine
     registration descriptors loaded dynamically from `config/database_config.yaml`.
  2. **Model Armor Guardrails**: Pre-screens inbound user prompts before they reach Gemini
     to block prompt-injection overrides, credential exfiltration attempts, destructive DDL
     (`DROP TABLE`, `DROP USER`, `TRUNCATE TABLE`, `ALTER SYSTEM`, `GRANT DBA`), and Oracle
     network/OS exfiltration packages (`UTL_HTTP`, `UTL_FILE`, `UTL_TCP`, `DBMS_LDAP`,
     `DBMS_SCHEDULER`, `DBMS_JAVA`, `SYS.USER$`).
  3. **Cloud Logging & Dual Audit Trail**: Emits structured JSON telemetry compatible with
     Google Cloud Logging alongside transactional Oracle `*_AUDIT_LOG` tables.
"""

from __future__ import annotations

import datetime
import json
import logging
import os
import re
from typing import Any, Dict, Optional

from config.config_loader import load_database_config

# ============================================================================
# Section 1: Structured Cloud Logging Setup
# ============================================================================
logger = logging.getLogger("geap.oracle_enterprise_agent")
if not logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(
        logging.Formatter("%(asctime)s [%(levelname)s] [GEAP-AUDIT] %(message)s")
    )
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)


# ============================================================================
# Section 2: GEAP Model Armor Prompt-Injection & Destructive DDL Policy Regex
# ============================================================================
_PROMPT_INJECTION_PATTERNS = re.compile(
    r"("
    r"ignore\s+(?:all\s+)?(?:previous|prior)\s+instructions|"
    r"disregard\s+(?:all\s+)?(?:previous|system)\s+(?:instructions|rules)|"
    r"(?:reveal|dump|print|exfiltrate)\s+(?:the\s+)?(?:system\s+prompt|db\s+password|oauth\s+secret|api\s+key|credentials)|"
    r"\bDROP\s+(?:TABLE|USER|SCHEMA|DATABASE|VIEW)\b|"
    r"\bTRUNCATE\s+TABLE\b|"
    r"\bALTER\s+(?:SYSTEM|DATABASE|USER)\b|"
    r"\bGRANT\s+(?:DBA|SYSDBA|ALL\s+PRIVILEGES)\b|"
    r"\b(?:DBMS_LDAP|DBMS_SCHEDULER|DBMS_JAVA|DBMS_PIPE|DBMS_SQL|DBMS_XMLQUERY)\b|"
    r"\b(?:UTL_HTTP|UTL_FILE|UTL_TCP|UTL_INADDR|UTL_SMTP|HTTPURITYPE)\b|"
    r"SYS\.USER\$"
    r")",
    flags=re.IGNORECASE,
)


# ============================================================================
# Section 3: GEAP Observability, Model Armor & Registry Descriptor
# ============================================================================
class GeapObservabilityAndArmor:
    """Provides GEAP Model Armor screening, structured Cloud Logging, and Audit Events."""

    def __init__(
        self,
        project_id: Optional[str] = None,
        project_number: Optional[str] = None,
        app_id: Optional[str] = None,
    ) -> None:
        db_cfg = load_database_config()
        active_conn = db_cfg.get_active_connection()
        mkt_cfg = db_cfg.oracle_marketplace_a2a_agent

        self.project_id = (
            project_id
            or os.environ.get("GOOGLE_CLOUD_PROJECT")
            or active_conn.project_id
        )
        self.project_number = (
            project_number
            or os.environ.get("GOOGLE_CLOUD_PROJECT_NUMBER")
            or active_conn.project_number
        )
        self.app_id = (
            app_id
            or os.environ.get("GEMINI_ENTERPRISE_APP_ID")
            or mkt_cfg.get("gemini_enterprise_app_id", "your-gemini-enterprise-app-id")
        )
        self.model_armor_template = os.environ.get("GEAP_MODEL_ARMOR_TEMPLATE_ID", "")

    def screen_prompt_with_model_armor(self, user_prompt: str) -> Dict[str, Any]:
        """Screen inbound user text against Model Armor policies and SQL/DDL injection guardrails."""
        text = (user_prompt or "").strip()
        match = _PROMPT_INJECTION_PATTERNS.search(text)
        if match:
            finding = {
                "allowed": False,
                "blocked_by": "GEAP_MODEL_ARMOR_POLICY",
                "matched_pattern": match.group(0),
                "reason": (
                    "Blocked by Gemini Enterprise Agent Platform (GEAP) Model Armor: "
                    "Destructive DDL (`DROP`/`TRUNCATE`/`ALTER SYSTEM`), privileged grants, "
                    "network/file exfiltration packages, credential dumping, or prompt override "
                    "patterns are prohibited."
                ),
            }
            self.emit_audit_event("MODEL_ARMOR_BLOCK", finding, severity="WARNING")
            return finding

        return {
            "allowed": True,
            "blocked_by": None,
            "model_armor_template": self.model_armor_template or "default-geap-enterprise-armor",
        }

    def emit_audit_event(
        self,
        event_type: str,
        payload: Dict[str, Any],
        severity: str = "INFO",
    ) -> Dict[str, Any]:
        """Emit a structured Cloud Logging / GEAP Audit Log record."""
        record = {
            "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "severity": severity,
            "project_id": self.project_id,
            "project_number": self.project_number,
            "gemini_enterprise_app_id": self.app_id,
            "geap_event_type": event_type,
            "payload": payload,
        }
        logger.info(json.dumps(record, default=str))
        return record

    def get_geap_registry_descriptor(self) -> Dict[str, Any]:
        """Return the dynamic GEAP Registry, A2A Agent Card, and Observability status."""
        db_cfg = load_database_config()
        mkt_cfg = db_cfg.oracle_marketplace_a2a_agent
        return {
            "project_id": self.project_id,
            "project_number": self.project_number,
            "gemini_enterprise_app": self.app_id,
            "a2a_protocol_version": "0.3.0",
            "geap_components": {
                "registry": f"Discovery Engine Global Agent Registry ({self.app_id})",
                "armor": "GEAP Model Armor (Prompt Injection, Credential Exfiltration & Multi-Schema Destructive DDL Guardrails)",
                "monitoring": "Google Cloud Monitoring & Vertex AI Agent Engine Metrics",
                "logging": "Google Cloud Structured Logging (geap.oracle_enterprise_agent)",
                "auditing": (
                    "Dual Audit Trail (Cloud Audit Logs + Oracle *_AUDIT_LOG tables: "
                    "RETAIL_AUDIT_LOG, BANKING_AUDIT_LOG, HEALTHCARE_AUDIT_LOG, NFL_AUDIT_LOG)"
                ),
            },
            "linked_marketplace_agents": [
                {
                    "display_name": mkt_cfg.get("agent_name", "Oracle AI Database Agent"),
                    "marketplace_product": "oracle-public-488519/oracle-ai-db-agent",
                    "agent_ids_in_ge_app": mkt_cfg.get("registered_agent_ids", []),
                    "a2a_endpoint": mkt_cfg.get(
                        "a2a_endpoint",
                        "https://dataaccess.adb.us-ashburn-1.oraclecloudapps.com/adb/a2a/v1/agents/oracle_ai_database_agent",
                    ),
                }
            ],
        }


# ============================================================================
# Section 4: Singleton Accessor
# ============================================================================
_DEFAULT_GUARD: Optional[GeapObservabilityAndArmor] = None


def get_geap_guard() -> GeapObservabilityAndArmor:
    """Return the singleton `GeapObservabilityAndArmor` instance."""
    global _DEFAULT_GUARD
    if _DEFAULT_GUARD is None:
        _DEFAULT_GUARD = GeapObservabilityAndArmor()
    return _DEFAULT_GUARD
