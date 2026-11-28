"""验收标准 1：keyword 命中 3 家时只返回名称、行业与 company_id 三个字段。"""

from __future__ import annotations

import json

from app.tools.member_company_lookup import MAX_CANDIDATES


def test_keyword_three_hits_returns_exactly_three_company_cards(tool, ops):
    """「科技」在虚构数据里命中 3 家（示例科技 / 澜溪生物科技 / 青禾食品科技）。"""
    inv = tool(ops, {"keyword": "科技"})
    assert inv.payload["status"] == "ambiguous"
    assert len(inv.payload["candidates"]) == 3


def test_candidate_items_have_only_three_fields(tool, ops):
    inv = tool(ops, {"keyword": "科技"})
    for item in inv.payload["candidates"]:
        assert set(item) == {"name", "industry", "company_id"}, item


def test_candidate_payload_has_no_detail_leakage(tool, ops):
    """候选层不得携带会员等级、站点、联系人、租约等任何详情字段。"""
    inv = tool(ops, {"keyword": "科技"})
    body = json.dumps(inv.payload, ensure_ascii=False)
    for forbidden in (
        "membership_level",
        "金卡会员",
        "SITE-A",
        "北区一号楼",
        "lease_end_month",
        "contacts",
        "PERSON_",
        "recent_activities",
    ):
        assert forbidden not in body, f"候选层泄露了详情字段: {forbidden}"


def test_candidates_capped_at_five(tool, ops):
    """每项只查到一个字符级公共片段时，也绝不超过 5 家。"""
    inv = tool(ops, {"keyword": "有限公司"})
    assert inv.payload["status"] == "ambiguous"
    assert len(inv.payload["candidates"]) == MAX_CANDIDATES == 5
    assert inv.payload.get("candidates_truncated") is True


def test_single_hit_returns_detail_not_candidate_list(tool, ops):
    inv = tool(ops, {"keyword": "云启数据"})
    assert inv.payload["status"] == "resolved"
    assert "candidates" not in inv.payload
    assert inv.payload["company"]["name"] == "云启数据服务有限公司"
