"""验收标准 2：结果不含手机号与邮箱，联系人姓名在模型请求体中为占位符。"""

from __future__ import annotations

import json
import re

from app.tools.executor import ToolExecutor, scrub
from app.tools.schema import RESULT_SCHEMA

PHONE_RE = re.compile(r"1[3-9]\d{9}")
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")


def test_contacts_only_expose_name_and_title(tool, ops):
    inv = tool(ops, {"keyword": "示例科技", "fields": ["contacts"]})
    contacts = inv.payload["company"]["contacts"]
    assert contacts, "虚构企业应有联系人"
    for c in contacts:
        assert set(c) == {"name", "title"}, c


def test_payload_has_no_phone_or_email(tool, ops):
    inv = tool(ops, {"keyword": "示例科技"})
    body = json.dumps(inv.payload, ensure_ascii=False)
    assert PHONE_RE.search(body) is None, "工具结果出现手机号"
    assert EMAIL_RE.search(body) is None, "工具结果出现邮箱"
    assert "138" not in body
    assert "@" not in body


def test_contact_names_are_placeholders_in_model_request(executor, ops):
    """模型请求体里是 [PERSON_n]，真实姓名一个都搜不到。"""
    res = executor.run(ops, {"keyword": "示例科技"}, "示例科技的对接人是谁")
    request = res.request_json
    assert "[PERSON_1]" in request
    assert "[PERSON_2]" in request
    for real_name in ("岑知远", "郁南嘉"):
        assert real_name not in request, f"模型请求体泄露真实姓名: {real_name}"


def test_pii_map_is_kept_outside_model_request(executor, ops):
    res = executor.run(ops, {"keyword": "示例科技"}, "对接人是谁")
    assert res.invocation.vault.as_map() == {"[PERSON_1]": "岑知远", "[PERSON_2]": "郁南嘉"}
    assert "pii_map_size" in res.model_request
    assert res.model_request["pii_map_size"] == 2
    assert "岑知远" not in json.dumps(res.model_request, ensure_ascii=False)


def test_backfill_restores_real_name_for_display(executor, ops):
    res = executor.run(ops, {"keyword": "示例科技"}, "对接人是谁")
    human = ToolExecutor.render_for_human(res.invocation)
    assert "岑知远" in human
    assert "[PERSON_1]" not in human


def test_schema_marks_contact_name_as_pii():
    item = RESULT_SCHEMA["properties"]["company"]["properties"]["contacts"]["items"]
    assert item["properties"]["name"]["x-pii"] is True
    assert "phone" not in item["properties"]
    assert "email" not in item["properties"]


def test_executor_scrub_is_a_real_backstop():
    """反向对照：故意把手机号与邮箱塞进去，清洗必须真的命中。"""
    text = "联系人 张三 13800001234 mail: a.b@corp.test"
    cleaned, hits = scrub(text)
    assert hits == 2
    assert "13800001234" not in cleaned
    assert "a.b@corp.test" not in cleaned
    assert "[PHONE_REDACTED]" in cleaned and "[EMAIL_REDACTED]" in cleaned
