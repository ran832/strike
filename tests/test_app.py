from fastapi.testclient import TestClient

from strike.app import app

client = TestClient(app)


def test_health():
    r = client.get("/healthz")
    assert r.status_code == 200 and r.json()["ok"]


def test_index_served():
    r = client.get("/")
    assert r.status_code == 200 and "STRIKE" in r.text


def test_snapshot_shape():
    s = client.get("/api/snapshot/abcd").json()
    assert s["symbol"] == "ABCD"
    assert s["bid"] < s["ask"]
    assert len(s["bids"]) == 12 and len(s["asks"]) == 12
    assert s["bids"][0]["price"] >= s["bids"][-1]["price"]


def test_guards_endpoint():
    g = client.get("/api/guards").json()
    assert g["max_trades"] == 3 and g["loss_limit"] == -150


def test_websocket_streams():
    with client.websocket_connect("/ws/ABCD") as ws:
        m = ws.receive_json()
        assert m["snap"]["symbol"] == "ABCD" and "guards" in m
