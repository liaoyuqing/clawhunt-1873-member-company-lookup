"""调试路由冒烟：/healthz、/tools、/tools/member_company_lookup。"""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app


def test_healthz():
    with TestClient(app) as client:
        resp = client.get("/healthz")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok", "tool": "member_company_lookup"}


def test_tools_endpoint_declares_limits():
    with TestClient(app) as client:
        body = client.get("/tools").json()
    assert body["read_only"] is True
    assert body["max_rows_per_call"] == 5
    assert body["max_result_chars"] == 3000
    assert body["tools"][0]["function"]["name"] == "member_company_lookup"


def test_route_call_returns_candidates_without_pii():
    with TestClient(app) as client:
        resp = client.post(
            "/tools/member_company_lookup",
            json={"keyword": "科技"},
            headers={"X-Debug-User": "u-ops-lead"},
        )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ambiguous"
    assert len(body["result"]["candidates"]) == 3
    assert "@" not in body["model_request_preview"]


def test_route_call_scoped_to_south_is_empty():
    with TestClient(app) as client:
        resp = client.post(
            "/tools/member_company_lookup",
            json={"keyword": "示例科技"},
            headers={"X-Debug-User": "u-sales-south"},
        )
    assert resp.json()["status"] == "empty"


def test_unknown_debug_user_is_rejected():
    with TestClient(app) as client:
        resp = client.post(
            "/tools/member_company_lookup",
            json={"keyword": "示例科技"},
            headers={"X-Debug-User": "u-nobody"},
        )
    assert resp.status_code == 400
