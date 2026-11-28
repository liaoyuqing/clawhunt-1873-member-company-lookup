"""契约测试：参数校验、工具描述里的限制、结果长度上限、注册表。"""

from __future__ import annotations

import pytest

from app.tools.registry import default_registry
from app.tools.schema import FIELD_KEYS, PARAMETERS_SCHEMA, TOOL_DESCRIPTION


@pytest.mark.parametrize(
    "args",
    [
        {},
        {"keyword": "示例", "company_id": "11111111-1111-4111-8111-000000000001"},
        {"keyword": "短"},
        {"keyword": "长" * 51},
        {"company_id": "not-a-uuid"},
        {"keyword": "示例", "fields": ["unknown_block"]},
        {"keyword": "示例", "fields": []},
        {"keyword": "示例", "bogus": 1},
    ],
)
def test_invalid_arguments_are_rejected(ops, tool, args):
    inv = tool(ops, args)
    assert inv.payload["status"] == "error"
    assert inv.payload["error"]["code"] == "invalid_arguments"


def test_schema_declares_mutual_exclusion():
    assert PARAMETERS_SCHEMA["properties"]["keyword"]["minLength"] == 2
    assert PARAMETERS_SCHEMA["properties"]["keyword"]["maxLength"] == 50
    assert set(PARAMETERS_SCHEMA["properties"]["fields"]["items"]["enum"]) == set(FIELD_KEYS)
    assert len(PARAMETERS_SCHEMA["oneOf"]) == 2


def test_tool_description_states_the_limits():
    assert "不能用于导出名单" in TOOL_DESCRIPTION
    assert "最多查询 5 家" in TOOL_DESCRIPTION
    assert "只读" in TOOL_DESCRIPTION


def test_fields_projection_only_returns_requested_blocks(ops, tool):
    inv = tool(ops, {"keyword": "示例科技", "fields": ["basic"]})
    company = inv.payload["company"]
    assert set(company) == {"company_id", "name", "basic"}


def test_default_fields_returns_all_four_blocks(ops, tool):
    inv = tool(ops, {"keyword": "示例科技"})
    company = inv.payload["company"]
    assert {"basic", "membership", "contacts", "recent_activities"} <= set(company)


def test_result_length_is_capped(ops, tool):
    inv = tool(ops, {"keyword": "示例科技"})
    assert inv.char_count <= 3000


def test_registry_exposes_single_readonly_tool(crm):
    registry = default_registry(crm)
    assert registry.names() == ["member_company_lookup"]
    spec = registry.spec("member_company_lookup")
    assert spec.read_only is True
    assert spec.export_forbidden is True
    assert spec.max_rows_per_call == 5
    model_tools = registry.model_tools()
    assert model_tools[0]["type"] == "function"
    assert model_tools[0]["function"]["name"] == "member_company_lookup"


def test_readonly_tool_does_not_mutate_crm_records(ops, tool, crm):
    """只读性质对照：调用前后虚构数据完全一致。"""
    before = [dict(r.__dict__ if hasattr(r, "__dict__") else {}) for r in ()]
    snapshot = [(r.company_id, r.membership_level, r.recent_activity_count) for r in crm.records]
    tool(ops, {"keyword": "示例科技"})
    tool(ops, {"keyword": "科技"})
    after = [(r.company_id, r.membership_level, r.recent_activity_count) for r in crm.records]
    assert snapshot == after
    assert before == []
