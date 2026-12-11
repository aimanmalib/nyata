"""MCP server at /mcp: three deterministic tools, the HTTP API's answers and rate limit (PRD K13, H7)."""

import asyncio
import json

import pytest
from fastapi.testclient import TestClient
from mcp import Client

from nyata import config, mcp_server
from nyata.app import app
from nyata.inputs import catalogue

HEADERS = {"accept": "application/json, text/event-stream", "content-type": "application/json"}
TOOLS = {"check_panel", "check_battery", "check_kit"}
DENSE_PANEL = {"pmax_w": 300, "length_mm": 1000, "width_mm": 500}


def _rpc(client, method, params=None, *, rid=1, headers=None):
    body = {"jsonrpc": "2.0", "id": rid, "method": method, "params": params or {}}
    return client.post(config.load("mcp")["path"], headers=headers or HEADERS, json=body)


async def _in_process(name, arguments):
    async with Client(mcp_server.server) as client:
        listed = await client.list_tools()
        result = await client.call_tool(name, arguments)
        return listed, result


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def test_tool_list_names_three_read_only_tools_with_every_field_from_config(client):
    r = _rpc(client, "tools/list")
    assert r.status_code == 200
    tools = {t["name"]: t for t in r.json()["result"]["tools"]}
    assert set(tools) == TOOLS == set(config.load("mcp")["tools"])
    cat = catalogue()
    for name, tool in tools.items():
        assert tool["annotations"]["readOnlyHint"] is True
        for component in config.load("mcp")["tools"][name]["components"]:
            assert component in tool["inputSchema"]["properties"]
            for field in cat[component]:
                assert field in tool["description"], f"{name} does not list {component}.{field}"


def test_check_panel_over_http_matches_the_api_route(client):
    r = _rpc(client, "tools/call", {"name": "check_panel", "arguments": {"panel": DENSE_PANEL}})
    assert r.status_code == 200
    result = r.json()["result"]
    assert result["isError"] is False
    via_mcp = result["structuredContent"]
    via_api = client.post("/api/check/panel?lang=en", json={"panel": DENSE_PANEL}).json()
    assert via_mcp == via_api
    assert via_mcp["summary"]["impossible"] >= 1, (
        "300 W on half a square metre is above every module on record"
    )


def test_in_process_client_calls_each_tool_and_gets_structured_findings():
    calls = {
        "check_panel": {"panel": DENSE_PANEL},
        "check_battery": {"battery": {"nominal_v": 12.8, "capacity_ah": 100, "energy_wh": 2560}},
        "check_kit": {
            "panel": {"pmax_w": 100, "length_mm": 1000, "width_mm": 500},
            "kit": {"headline_w": 3000, "panel_count": 1},
            "inverter": {"continuous_w": 3000},
        },
    }
    for name, arguments in calls.items():
        listed, result = asyncio.run(_in_process(name, arguments))
        assert {t.name for t in listed.tools} == TOOLS
        assert not result.is_error, name
        out = result.structured_content
        assert out["check"] == name.removeprefix("check_") and out["findings"]
        assert sum(out["summary"].values()) == len(out["findings"])
    battery = asyncio.run(_in_process("check_battery", calls["check_battery"]))[1].structured_content
    assert any(f["rule_id"] == "BT-01" and f["status"] == "inconsistent" for f in battery["findings"])


@pytest.mark.parametrize("locale", ["en", "ms"])
def test_bad_values_come_back_as_a_tool_error_in_the_asked_language(client, locale):
    args = {"panel": {"pmax_w": -5}, "locale": locale}
    r = _rpc(client, "tools/call", {"name": "check_panel", "arguments": args})
    result = r.json()["result"]
    assert result["isError"] is True
    message = result["content"][0]["text"]
    expected = config.messages(locale)["api"]["errors"]["bad_number"].format(field="panel.pmax_w")
    assert expected in message


def test_unknown_site_is_a_tool_error_not_a_guess(client):
    args = {"kit": {"headline_w": 1000}, "site": {"lat": 200, "lon": 0}}
    result = _rpc(client, "tools/call", {"name": "check_kit", "arguments": args}).json()["result"]
    assert result["isError"] is True
    assert config.messages("en")["api"]["errors"]["bad_site"] in result["content"][0]["text"]


def test_mcp_shares_the_api_rate_limit(client):
    limit = config.load("api")["rate_limit"]["requests"]
    for i in range(limit):
        assert _rpc(client, "tools/list", rid=i).status_code == 200
    blocked = _rpc(client, "tools/list", rid=limit)
    assert blocked.status_code == 429 and int(blocked.headers["retry-after"]) >= 1


def test_unknown_host_is_refused():
    with TestClient(app, base_url="http://evil.example") as c:
        assert _rpc(c, "tools/list").status_code in (400, 421)


def test_other_paths_still_404(client):
    assert client.get("/no-such-page").status_code == 404
    assert json.loads(client.get("/healthz").text)["status"] == "ok"


def test_example_agent_keeps_only_the_listing_whose_numbers_hold(monkeypatch):
    import importlib.util
    from pathlib import Path

    from tests.test_sunlight import recorded

    monkeypatch.setattr("nyata.sunlight.fetch_json", recorded("kota_kinabalu"))

    path = Path(__file__).resolve().parent.parent / "examples" / "agent.py"
    spec = importlib.util.spec_from_file_location("example_agent", path)
    agent = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(agent)
    code = asyncio.run(agent.shop(mcp_server.server, path.parent / "candidates.json"))
    log = "\n".join(agent.LOG)
    assert code == 0
    assert log.count("-> keep") == 1 and log.count("-> drop") == 2
    assert "Recommendation: [B]" in log
