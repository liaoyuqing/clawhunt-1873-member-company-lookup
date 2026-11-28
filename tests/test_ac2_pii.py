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


def test_whitelist_projection_drops_any_extra_contact_field(tool, ops):
    """结构式防线（不是正则）：联系人对象只按白名单投影 name/title。

    把 CRM 侧的联系人换成「字段更多」的对抗样本——多出手机、邮箱、即时通讯号、
    分机、备注五个键——工具结果仍只可能出现 name 与 title，证明脱敏靠白名单
    投影而不是靠事后正则匹配。
    """
    from app.tools.pii import PiiVault

    row = {
        "company_id": "11111111-1111-4111-8111-000000000099",
        "name": "对抗样本测试有限公司",
        "short_name": "对抗样本",
        "industry": "测试用虚构行业",
        "site_code": "SITE-A",
        "site_name": "北区一号楼",
        "membership_level": "普通会员",
        "occupancy_status": "在驻",
        "lease_end_month": "2027-01",
        "owner_role": "招商专员",
        "contacts": [
            {
                "name": "测试联系人甲",
                "title": "负责人",
                "phone": "13800009999",
                "email": "leak@example-fictional.test",
                "im_id": "wx_leak_candidate",
                "extension": "8021",
                "remark": "内部备注不得外传",
            }
        ],
        "recent_activity_count": 1,
        "recent_ticket_count": 0,
    }
    inv = tool._detail(row, ["contacts"], PiiVault())
    contact = inv.payload["company"]["contacts"][0]
    assert set(contact) == {"name", "title"}
    for leaked in ("13800009999", "leak@example-fictional.test", "wx_leak_candidate", "8021", "内部备注不得外传"):
        assert leaked not in inv.text, f"白名单投影漏了字段: {leaked}"


def test_scrub_does_not_corrupt_names_or_identifiers():
    """反向对照之二：清洗不能误伤——中文姓名与 UUID 字面量必须原样保留。"""
    sample = "联系人 岑知远，企业 id 11111111-1111-4111-8111-000000000001，近 30 天 6 次活动"
    cleaned, hits = scrub(sample)
    assert hits == 0
    assert cleaned == sample


def test_scrub_ignores_longer_digit_runs():
    """11 位号码被判定的前提是前后不接数字，长数字串里的片段不误判。"""
    cleaned, hits = scrub("订单号 913800001234567")
    assert hits == 0
    assert cleaned == "订单号 913800001234567"

