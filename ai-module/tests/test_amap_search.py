from tools import amap_geo


def test_search_places_parses_pois_and_uses_server_key(monkeypatch):
    monkeypatch.setattr(amap_geo, "AMAP_WEB_KEY", "server-key")
    captured = {}

    class _Response:
        def json(self):
            return {
                "status": "1",
                "pois": [{
                    "id": "poi-1",
                    "name": "万达广场",
                    "address": "三明市梅列区东新四路",
                    "adname": "梅列区",
                    "location": "117.639184,26.270224",
                }],
            }

    def fake_get(url, params, timeout):
        captured.update({"url": url, "params": params, "timeout": timeout})
        return _Response()

    monkeypatch.setattr(amap_geo.requests, "get", fake_get)
    items = amap_geo.search_places("三明万达", limit=3)

    assert captured["params"]["key"] == "server-key"
    assert captured["params"]["keywords"] == "三明万达"
    assert captured["params"]["offset"] == 3
    assert items == [{
        "id": "poi-1",
        "name": "万达广场",
        "address": "三明市梅列区东新四路",
        "district": "梅列区",
        "longitude": 117.639184,
        "latitude": 26.270224,
    }]

def test_address_search_endpoint_requires_internal_token_and_returns_items(monkeypatch):
    from fastapi.testclient import TestClient
    import server

    monkeypatch.setattr(server, "AI_INTERNAL_TOKEN", "test-token")
    monkeypatch.setattr(
        "tools.amap_geo.search_places",
        lambda keyword, limit=8: [{"name": keyword, "address": "测试地址"}],
    )
    client = TestClient(server.app)
    denied = client.get("/api/ai/address/search", params={"keyword": "三明"})
    allowed = client.get(
        "/api/ai/address/search",
        params={"keyword": "三明"},
        headers={"X-Internal-Token": "test-token"},
    )
    assert denied.status_code == 401
    assert allowed.status_code == 200
    assert allowed.json()["items"][0]["address"] == "测试地址"
