"""验收标准 3：数据范围外的企业返回空结果，CRM 桩收到的请求带当前用户身份。"""

from __future__ import annotations

from app.crm.client import ScopeError


def test_out_of_scope_keyword_returns_empty(south, tool):
    """u-sales-south 只辖 SITE-B；SITE-A 的「示例科技」对它应当查不到。"""
    inv = tool(south, {"keyword": "示例科技"})
    assert inv.payload == {"status": "empty", "candidates": []}


def test_out_of_scope_company_id_returns_empty(south, tool):
    inv = tool(south, {"company_id": "11111111-1111-4111-8111-000000000001"})
    assert inv.payload["status"] == "empty"
    assert "company" not in inv.payload


def test_out_of_scope_and_nonexistent_are_indistinguishable(south, tool):
    """越权对象与不存在的 id 必须同形，避免泄露对象存在性。"""
    out_of_scope = tool(south, {"company_id": "11111111-1111-4111-8111-000000000001"})
    missing = tool(south, {"company_id": "99999999-9999-4999-8999-999999999999"})
    assert out_of_scope.payload == missing.payload == {"status": "empty", "candidates": []}


def test_same_company_visible_to_scoped_owner(ops, tool):
    """同一家企业，全局账号查得到 —— 说明空结果是范围造成的，不是数据缺失。"""
    inv = tool(ops, {"company_id": "11111111-1111-4111-8111-000000000001"})
    assert inv.payload["status"] == "resolved"
    assert inv.payload["company"]["name"] == "示例科技有限公司"


def test_crm_stub_receives_current_user_identity(south, tool, crm):
    tool(south, {"keyword": "澜溪"})
    assert len(crm.calls) == 1
    call = crm.calls[0]
    assert call.method == "GET"
    assert call.path == "/crm/companies"
    assert call.params["keyword"] == "澜溪"
    assert call.headers["X-User-Id"] == "u-sales-south"
    assert call.headers["X-Org-Id"] == "org-demo-0001"
    assert call.headers["Authorization"].endswith("u-sales-south")


def test_detail_call_carries_identity_and_target_id(ops, tool, crm):
    tool(ops, {"company_id": "11111111-1111-4111-8111-000000000007"})
    call = crm.calls[-1]
    assert call.path == "/crm/companies/11111111-1111-4111-8111-000000000007"
    assert call.headers["X-User-Id"] == "u-ops-lead"


def test_two_identities_produce_two_distinct_headers(north, south, tool, crm):
    tool(north, {"keyword": "示例科技"})
    tool(south, {"keyword": "示例科技"})
    assert [c.headers["X-User-Id"] for c in crm.calls] == ["u-sales-north", "u-sales-south"]


def test_missing_identity_is_rejected_before_any_crm_call(tool, crm):
    inv = tool(None, {"keyword": "示例科技"})
    assert inv.payload["status"] == "error"
    assert inv.payload["error"]["code"] == "missing_identity"
    assert crm.calls == []


def test_crm_stub_refuses_headerless_call(crm):
    """桩本身也守一道：没有身份的调用不能拿到数据。"""
    try:
        crm.search_companies("示例", None)
    except ScopeError as exc:
        assert "身份" in str(exc)
    else:
        raise AssertionError("CRM 桩应拒绝无身份调用")
