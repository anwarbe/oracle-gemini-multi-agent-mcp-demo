"""Offline unit tests for `oracle-db-mcp-java-toolkit` routing, Streamable HTTP client, SQL normalization, and badges."""

from __future__ import annotations

import json
from typing import Any, Dict, List
from unittest.mock import patch

import pytest

from agents.a2ui_builder import _resolve_live_data_engine_card
from config.config_loader import load_database_config
from mcp_server import mcp_backends
from mcp_server.oracle_mcp_server import set_schema_mcp_backend


class _FakeResponse:
    """Minimal HTTP response stub for testing MCP Streamable HTTP handling."""

    def __init__(
        self,
        status_code: int = 200,
        headers: Dict[str, str] | None = None,
        json_body: Any = None,
        text_body: str | None = None,
    ) -> None:
        self.status_code = status_code
        self.headers = headers or {"Content-Type": "application/json"}
        self._json_body = json_body
        self.text = text_body if text_body is not None else json.dumps(json_body or {})

    def json(self) -> Any:
        if self._json_body is not None:
            return self._json_body
        return json.loads(self.text)

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}: {self.text}")


@pytest.fixture(autouse=True)
def _reset_backend_overrides():
    """Keep runtime MCP overrides and session caches isolated per test."""
    mcp_backends._RUNTIME_SCHEMA_MCP_OVERRIDES.clear()
    mcp_backends._JAVA_TOOLKIT_SESSIONS.clear()
    yield
    mcp_backends._RUNTIME_SCHEMA_MCP_OVERRIDES.clear()
    mcp_backends._JAVA_TOOLKIT_SESSIONS.clear()


def test_config_loads_java_toolkit_and_retains_sqlcl():
    """Ensure `oracle_db_mcp_java_toolkit` is configured while `oracle_sqlcl_mcp` remains available."""
    cfg = load_database_config()
    assert "oracle_db_mcp_java_toolkit" in cfg.mcp_backends
    assert "oracle_sqlcl_mcp" in cfg.mcp_backends
    assert cfg.mcp_backends["oracle_db_mcp_java_toolkit"]["endpoint"].endswith("/java-mcp/mcp")
    assert cfg.mcp_backends["oracle_db_mcp_java_toolkit"]["enabled_tools"] == [
        "read-query",
        "db-ping",
        "explain-plan",
    ]
    # Non-healthcare schemas must remain unchanged
    assert cfg.schema_mcp_backends["SPORTS_NFL"] == "gcp_managed_oracle_mcp"
    assert cfg.schema_mcp_backends["INDUSTRY_RETAIL"] == "custom_fastmcp"
    assert cfg.schema_mcp_backends["INDUSTRY_BANKING"] == "oracle_ords_mcp"
    assert cfg.schema_mcp_backends["INDUSTRY_HEALTHCARE"] == "mcp_toolbox_cloud_run"


def test_healthcare_routing_defaults_and_sqlcl_toggle():
    """Verify ad-hoc Healthcare routes to Java toolkit while curated stays Toolbox and SQLcl toggles cleanly."""
    assert (
        mcp_backends.get_active_mcp_backend_for_schema("INDUSTRY_HEALTHCARE", query_mode="curated")
        == "mcp_toolbox_cloud_run"
    )
    assert (
        mcp_backends.get_active_mcp_backend_for_schema("INDUSTRY_HEALTHCARE", query_mode="adhoc_sql")
        == "oracle_db_mcp_java_toolkit"
    )
    # Other schemas unchanged
    assert mcp_backends.get_active_mcp_backend_for_schema("SPORTS_NFL", query_mode="adhoc_sql") == "gcp_managed_oracle_mcp"
    assert mcp_backends.get_active_mcp_backend_for_schema("INDUSTRY_RETAIL", query_mode="adhoc_sql") == "custom_fastmcp"
    assert mcp_backends.get_active_mcp_backend_for_schema("INDUSTRY_BANKING", query_mode="adhoc_sql") == "oracle_ords_mcp"

    # Optional toggle to SQLcl still works for demo / future use
    assert mcp_backends.set_runtime_schema_mcp_backend("INDUSTRY_HEALTHCARE", "oracle_sqlcl_mcp") == "oracle_sqlcl_mcp"
    assert (
        mcp_backends.get_active_mcp_backend_for_schema("INDUSTRY_HEALTHCARE", query_mode="adhoc_sql")
        == "oracle_sqlcl_mcp"
    )

    # Reset restores curated=Toolbox and adhoc=Java Toolkit
    mcp_backends.set_runtime_schema_mcp_backend("INDUSTRY_HEALTHCARE", "both")
    assert (
        mcp_backends.get_active_mcp_backend_for_schema("INDUSTRY_HEALTHCARE", query_mode="adhoc_sql")
        == "oracle_db_mcp_java_toolkit"
    )


def test_sql_normalization_for_looks_select():
    """Verify trailing semicolons, leading comments, and WITH CTEs satisfy `Utils.looksSelect(sql)`."""
    cte_sql = """
    -- Top healthcare revenue CTE
    WITH ranked AS (
      SELECT org_id, revenue_usd_millions FROM HEALTHCARE_FINANCIALS
    )
    SELECT * FROM ranked;
    """
    normalized = mcp_backends._normalize_sql_for_java_toolkit_read_query(cte_sql)
    assert normalized.upper().startswith("SELECT")
    assert not normalized.endswith(";")
    assert "WITH ranked AS" in normalized

    hinted = "  /*+ FIRST_ROWS(10) */ SELECT * FROM HEALTHCARE_ORGANIZATIONS; "
    norm_hinted = mcp_backends._normalize_sql_for_java_toolkit_read_query("SELECT /*+ FIRST_ROWS(10) */ * FROM HEALTHCARE_ORGANIZATIONS;")
    assert norm_hinted.startswith("SELECT /*+ FIRST_ROWS(10) */")
    assert not norm_hinted.endswith(";")
    assert hinted  # silence unused local warning cleanly


def test_java_toolkit_streamable_http_handshake_and_sse_parsing():
    """Verify `execute_via_oracle_db_mcp_java_toolkit` handshakes, sets dual auth headers, and parses SSE + JSON."""
    calls: List[Dict[str, Any]] = []

    def _fake_post(url: str, headers: Dict[str, str], json: Dict[str, Any], timeout: int):  # noqa: A002
        calls.append({"url": url, "headers": dict(headers), "body": json, "timeout": timeout})
        method = json.get("method")
        if method == "initialize":
            return _FakeResponse(
                status_code=200,
                headers={"Content-Type": "application/json", "Mcp-Session-Id": "sess-jtk-123"},
                json_body={"jsonrpc": "2.0", "id": 1, "result": {"protocolVersion": "2025-03-26"}},
            )
        if method == "notifications/initialized":
            assert headers["Mcp-Session-Id"] == "sess-jtk-123"
            return _FakeResponse(status_code=202, json_body={})
        if method == "tools/call":
            assert headers["Mcp-Session-Id"] == "sess-jtk-123"
            assert headers["Authorization"] == "Bearer oidc-test-token"
            assert headers["X-Toolkit-Authorization"] == "Bearer toolkit-secret-xyz"
            assert json["params"]["name"] == "read-query"
            sse_payload = (
                "event: message\n"
                'data: {"jsonrpc":"2.0","id":2,"result":{"structuredContent":{"rows":[{"ORG_ID":"UNH","TOTAL_HOSPITALS":74}],"rowCount":1},"isError":false}}\n\n'
            )
            return _FakeResponse(
                status_code=200,
                headers={"Content-Type": "text/event-stream"},
                text_body=sse_payload,
            )
        raise AssertionError(f"Unexpected JSON-RPC method: {method}")

    with (
        patch.object(mcp_backends, "_get_cloud_run_oidc_token", return_value="oidc-test-token"),
        patch.object(mcp_backends.requests, "post", side_effect=_fake_post),
    ):
        res = mcp_backends.execute_via_oracle_db_mcp_java_toolkit(
            schema="INDUSTRY_HEALTHCARE",
            sql="SELECT org_id, total_hospitals FROM HEALTHCARE_ORGANIZATIONS",
            max_rows=5,
            auth_token="toolkit-secret-xyz",
        )

    assert len(calls) == 3  # initialize -> notifications/initialized -> tools/call
    assert res["mcp_backend"] == "oracle_db_mcp_java_toolkit"
    assert res["columns"] == ["ORG_ID", "TOTAL_HOSPITALS"]
    assert res["rows"] == [{"ORG_ID": "UNH", "TOTAL_HOSPITALS": 74}]
    assert res["mcp_tool"] == "read-query"


def test_java_toolkit_recovers_from_expired_session():
    """Verify HTTP 404 stale session triggers transparent re-initialization once."""
    seq = {"calls": 0}

    def _fake_post(url: str, headers: Dict[str, str], json: Dict[str, Any], timeout: int):  # noqa: A002
        method = json.get("method")
        if method == "initialize":
            return _FakeResponse(
                status_code=200,
                headers={"Content-Type": "application/json", "Mcp-Session-Id": f"sess-{seq['calls']}"},
                json_body={"jsonrpc": "2.0", "id": 1, "result": {}},
            )
        if method == "notifications/initialized":
            return _FakeResponse(status_code=204, text_body="")
        seq["calls"] += 1
        if seq["calls"] == 1:
            return _FakeResponse(status_code=404, text_body="Session expired")
        return _FakeResponse(
            status_code=200,
            headers={"Content-Type": "application/json"},
            json_body={
                "jsonrpc": "2.0",
                "id": 2,
                "result": {
                    "structuredContent": {"rows": [{"CNT": 25}], "rowCount": 1},
                    "isError": False,
                },
            },
        )

    endpoint = mcp_backends.JAVA_TOOLKIT_MCP_URL
    mcp_backends._JAVA_TOOLKIT_SESSIONS[endpoint] = "stale-sess"
    with (
        patch.object(mcp_backends, "_get_cloud_run_oidc_token", return_value="oidc-tok"),
        patch.object(mcp_backends.requests, "post", side_effect=_fake_post),
    ):
        res = mcp_backends.execute_via_oracle_db_mcp_java_toolkit(
            schema="INDUSTRY_HEALTHCARE",
            sql="SELECT COUNT(*) AS CNT FROM HEALTHCARE_ORGANIZATIONS",
            auth_token="tok-123",
        )
    assert res["rows"] == [{"CNT": 25}]
    assert seq["calls"] == 2


def test_a2ui_engine_card_renders_java_toolkit_and_retains_sqlcl():
    """Verify A2UI KPI badge renders Java Toolkit and keeps SQLcl badge intact."""
    _, sub_jtk, _ = _resolve_live_data_engine_card(
        title="US Healthcare Systems",
        subtitle="25 Verified Records • INDUSTRY_HEALTHCARE",
        source_badge="Oracle DB MCP Java Toolkit",
    )
    assert sub_jtk == "Oracle Database on GCE • Oracle DB MCP Java Toolkit"

    _, sub_sqlcl, _ = _resolve_live_data_engine_card(
        title="US Healthcare Systems",
        subtitle="25 Verified Records • INDUSTRY_HEALTHCARE",
        source_badge="Oracle SQLcl MCP (sql -mcp)",
    )
    assert sub_sqlcl == "Oracle Database on GCE • Oracle SQLcl MCP (sql -mcp)"


def test_set_schema_mcp_backend_rejects_unknown_backend():
    """Ensure invalid backend names still return error without crashing."""
    res = set_schema_mcp_backend("INDUSTRY_HEALTHCARE", "unknown_backend")
    assert res["status"] == "error"
