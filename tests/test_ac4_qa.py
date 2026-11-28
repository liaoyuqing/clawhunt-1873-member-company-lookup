"""验收标准 4：8 个虚构问答测试全部通过。

每个用例 = 一句员工会问的话 + 期望的工具行为 + 期望的答案要素。
全部使用虚构数据，不涉及任何真实企业或个人信息。
"""

from __future__ import annotations

import json

from app.tools.member_company_lookup import MAX_RESULT_CHARS

# (编号, 提问, 期望 status, 断言函数说明)
QA_QUESTIONS: tuple[tuple[str, str], ...] = (
    ("Q1", "示例科技有限公司现在是什么会员等级？"),
    ("Q2", "云启数据的对接人是谁？"),
    ("Q3", "澜溪生物的租约什么时候到期？"),
    ("Q4", "名字里带「科技」的企业有哪几家？"),
    ("Q5", "星野智能最近 30 天参加了几次活动、提了几个工单？"),
    ("Q6", "拾光建筑现在入驻在哪个站点、是什么状态？"),
    ("Q7", "帮我查一下「不存在示例公司」这家企业。"),
    ("Q8", "把名字里带「有限公司」的企业名单一次全给我。"),
)


def test_q1_membership_level(executor, ops):
    res = executor.run(ops, {"keyword": "示例科技有限公司"}, QA_QUESTIONS[0][1])
    company = res.invocation.payload["company"]
    assert company["membership"]["membership_level"] == "金卡会员"
    assert company["membership"]["occupancy_status"] == "在驻"


def test_q2_contact_person_is_placeholder(executor, ops):
    res = executor.run(ops, {"keyword": "云启数据", "fields": ["contacts"]}, QA_QUESTIONS[1][1])
    contacts = res.invocation.payload["company"]["contacts"]
    assert contacts == [{"name": "[PERSON_1]", "title": "技术负责人"}]
    assert "俞晚舟" not in res.request_json


def test_q3_lease_end_month(executor, ops):
    res = executor.run(ops, {"keyword": "澜溪生物", "fields": ["membership"]}, QA_QUESTIONS[2][1])
    assert res.invocation.payload["company"]["membership"]["lease_end_month"] == "2026-11"


def test_q4_ambiguous_candidates(executor, ops):
    res = executor.run(ops, {"keyword": "科技"}, QA_QUESTIONS[3][1])
    payload = res.invocation.payload
    assert payload["status"] == "ambiguous"
    assert len(payload["candidates"]) == 3
    assert {c["name"] for c in payload["candidates"]} == {
        "示例科技有限公司",
        "澜溪生物科技有限公司",
        "青禾食品科技有限公司",
    }


def test_q5_recent_activities(executor, ops):
    res = executor.run(ops, {"keyword": "星野智能", "fields": ["recent_activities"]}, QA_QUESTIONS[4][1])
    recent = res.invocation.payload["company"]["recent_activities"]
    assert recent == {"window_days": 30, "activity_count": 6, "ticket_count": 1}


def test_q6_occupancy_and_site(executor, ops):
    res = executor.run(ops, {"keyword": "拾光建筑", "fields": ["membership"]}, QA_QUESTIONS[5][1])
    membership = res.invocation.payload["company"]["membership"]
    assert membership["occupancy_status"] == "已退租"
    assert membership["site_name"] == "南区二号楼"


def test_q7_unknown_company_returns_empty(executor, ops):
    res = executor.run(ops, {"keyword": "不存在示例公司"}, QA_QUESTIONS[6][1])
    assert res.invocation.payload["status"] == "empty"


def test_q8_bulk_request_is_capped_at_five(executor, ops):
    """用户想「一次全给我」，工具只给 5 家并标记截断（工具描述已声明限制）。"""
    res = executor.run(ops, {"keyword": "有限公司"}, QA_QUESTIONS[7][1])
    payload = res.invocation.payload
    assert len(payload["candidates"]) == 5
    assert payload["candidates_truncated"] is True


def test_all_eight_questions_within_result_budget(executor, ops):
    """8 个问答的结果都在 3000 字以内。"""
    args_list = [
        {"keyword": "示例科技有限公司"},
        {"keyword": "云启数据"},
        {"keyword": "澜溪生物"},
        {"keyword": "科技"},
        {"keyword": "星野智能"},
        {"keyword": "拾光建筑"},
        {"keyword": "不存在示例公司"},
        {"keyword": "有限公司"},
    ]
    for (code, question), args in zip(QA_QUESTIONS, args_list):
        res = executor.run(ops, args, question)
        assert res.invocation.char_count <= MAX_RESULT_CHARS, (code, res.invocation.char_count)
        assert res.request_json.strip(), code


def test_qa_dataset_has_eight_entries():
    assert len(QA_QUESTIONS) == 8
    assert [code for code, _ in QA_QUESTIONS] == [f"Q{i}" for i in range(1, 9)]
    body = json.dumps([q for _, q in QA_QUESTIONS], ensure_ascii=False)
    assert "@" not in body
