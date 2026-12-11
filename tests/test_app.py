from fastapi.testclient import TestClient

from nyata.app import app


def test_healthz_ok():
    r = TestClient(app).get("/healthz")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["name"]
