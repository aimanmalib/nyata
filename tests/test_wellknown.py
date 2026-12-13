"""Discovery files: the A2A agent card and the host verify file (ADR 0026)."""

from fastapi.testclient import TestClient

from nyata import __version__, config
from nyata.app import app

CARD = config.load("agent_card")["route"]
VERIFY = config.site()["verify_file"]


def test_agent_card_has_the_required_a2a_fields_and_points_at_mcp():
    r = TestClient(app).get(CARD)
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("application/json")
    card = r.json()
    for key in (
        "name",
        "description",
        "supportedInterfaces",
        "version",
        "capabilities",
        "defaultInputModes",
        "defaultOutputModes",
        "skills",
    ):
        assert card[key] or card[key] == {}, key
    assert card["name"] == config.site()["name"]
    assert card["version"] == __version__
    (iface,) = card["supportedInterfaces"]
    assert iface["url"] == config.site()["public_url"].rstrip("/") + config.load("mcp")["path"]
    assert iface["url"].startswith("https://")
    assert iface["protocolBinding"] and iface["protocolVersion"]


def test_agent_card_has_one_skill_per_mcp_tool():
    card = TestClient(app).get(CARD).json()
    tools = config.load("mcp")["tools"]
    assert [s["id"] for s in card["skills"]] == list(tools)
    for skill in card["skills"]:
        assert skill["name"] == tools[skill["id"]]["title"]
        assert skill["description"] and skill["tags"]


def test_agent_card_does_not_claim_an_a2a_endpoint():
    """No JSON-RPC, gRPC or HTTP+JSON A2A endpoint is served, so the card names none."""
    card = TestClient(app).get(CARD).json()
    bindings = {i["protocolBinding"] for i in card["supportedInterfaces"]}
    assert not bindings & {"JSONRPC", "GRPC", "HTTP+JSON"}
    assert "no A2A endpoint" in card["description"]


def test_verify_file_missing_is_404(tmp_path, monkeypatch):
    monkeypatch.setenv("NYATA_VERIFY_DIR", str(tmp_path / "absent"))
    r = TestClient(app).get(VERIFY["route"])
    assert r.status_code == 404


def test_verify_file_present_serves_its_first_line(tmp_path, monkeypatch):
    (tmp_path / VERIFY["file"]).write_text("token-abc123\nsecond line\n", encoding="utf-8")
    monkeypatch.setenv("NYATA_VERIFY_DIR", str(tmp_path))
    client = TestClient(app)
    r = client.get(VERIFY["route"])
    assert r.status_code == 200
    assert r.text == "token-abc123\n"
    assert r.headers["content-type"].startswith("text/plain")
    assert client.head(VERIFY["route"]).status_code == 200


def test_verify_file_empty_or_oversized_is_404(tmp_path, monkeypatch):
    monkeypatch.setenv("NYATA_VERIFY_DIR", str(tmp_path))
    target = tmp_path / VERIFY["file"]
    client = TestClient(app)
    target.write_text("\n", encoding="utf-8")
    assert client.get(VERIFY["route"]).status_code == 404
    target.write_text("x" * (VERIFY["max_bytes"] + 1), encoding="utf-8")
    assert client.get(VERIFY["route"]).status_code == 404


def test_well_known_routes_are_not_rate_limited_api_paths():
    from nyata import netguard

    assert not netguard.limited_path(CARD)
    assert not netguard.limited_path(VERIFY["route"])
