"""调试路由冒烟：/healthz、/tools、/demo/users、调用路由，以及「身份不能由请求方指定」。"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import ENV_DEMO_USER, app


@pytest.fixture()
def client(monkeypatch):
    """默认把服务端身份设为受限账号 u-sales-south（只管 SITE-B）。"""
    monkeypatch.setenv(ENV_DEMO_USER, "u-sales-south")
    with TestClient(app) as c:
        yield c


def test_healthz(client):
    resp = client.get("/healthz")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok", "tool": "member_company_lookup"}


def test_tools_endpoint_declares_limits(client):
    body = client.get("/tools").json()
    assert body["read_only"] is True
    assert body["max_rows_per_call"] == 5
    assert body["max_result_chars"] == 3000
    assert body["tools"][0]["function"]["name"] == "member_company_lookup"


def test_route_call_returns_candidates_without_pii(monkeypatch, client):
    monkeypatch.setenv(ENV_DEMO_USER, "u-ops-lead")
    resp = client.post("/tools/member_company_lookup", json={"keyword": "科技"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ambiguous"
    assert len(body["result"]["candidates"]) == 3
    assert "@" not in body["model_request_preview"]


def test_identity_header_cannot_raise_scope(client):
    """请求方塞身份请求头也没有用：范围仍由服务端身份决定，越权查询仍是空结果。"""
    resp = client.post(
        "/tools/member_company_lookup",
        json={"keyword": "示例科技"},
        headers={"X-Debug-User": "u-ops-lead", "X-User-Id": "u-ops-lead", "Authorization": "Bearer fake"},
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "empty"


def test_scope_changes_only_via_server_side_env(monkeypatch, client):
    """换成全局账号后同一查询才查得到——切换只能发生在服务端环境变量上。"""
    assert client.post("/tools/member_company_lookup", json={"keyword": "示例科技"}).json()["status"] == "empty"
    monkeypatch.setenv(ENV_DEMO_USER, "u-ops-lead")
    assert client.post("/tools/member_company_lookup", json={"keyword": "示例科技"}).json()["status"] == "resolved"


def test_demo_users_lists_names_only(client):
    body = client.get("/demo/users").json()
    assert body["available"] == ["u-ops-lead", "u-sales-north", "u-sales-south"]
    assert body["active"] == "u-sales-south"
    assert body["source"] == "env:" + ENV_DEMO_USER
    assert "Bearer" not in str(body)
