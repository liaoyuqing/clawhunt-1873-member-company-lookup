"""验收标准 4：8 个虚构问答测试。

每个用例 = 一句员工会问的话 + 期望的工具行为 + 期望的答案要素。
本文件恰好 8 个用例，与验收标准「8 个虚构问答测试」逐条对应；
另两条横切断言（结果长度预算、问答清单完整性）放在 test_contract.py，
避免把 AC4 的用例数说成 10。
全部使用虚构数据，不涉及任何真实企业或个人信息。
"""

from __future__ import annotations

# (编号, 提问)。test_contract.py 会断言这份清单恰有 8 条且编号连续。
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
    """Q1 问会员等级：返回金卡会员 + 在驻。"""
    question = dict(QA_QUESTIONS)["Q1"]
    res = executor.run(ops, {"keyword": "示例科技有限公司"}, question)
    membership = res.invocation.payload["company"]["membership"]
    assert membership["membership_level"] == "金卡会员"
    assert membership["occupancy_status"] == "在驻"


def test_q2_contact_person_is_placeholder(executor, ops):
    """Q2 问对接人：只给占位符姓名 + 职务，真实姓名不进模型请求体。"""
    question = dict(QA_QUESTIONS)["Q2"]
    res = executor.run(ops, {"keyword": "云启数据", "fields": ["contacts"]}, question)
    contacts = res.invocation.payload["company"]["contacts"]
    assert contacts == [{"name": "[PERSON_1]", "title": "技术负责人"}]
    assert "俞晚舟" not in res.request_json


def test_q3_lease_end_month(executor, ops):
    """Q3 问租约到期：返回月份粒度 2026-11。"""
    question = dict(QA_QUESTIONS)["Q3"]
    res = executor.run(ops, {"keyword": "澜溪生物", "fields": ["membership"]}, question)
    assert res.invocation.payload["company"]["membership"]["lease_end_month"] == "2026-11"


def test_q4_ambiguous_candidates(executor, ops):
    """Q4 问「带科技的有哪几家」：命中 3 家，只给三元组。"""
    question = dict(QA_QUESTIONS)["Q4"]
    payload = executor.run(ops, {"keyword": "科技"}, question).invocation.payload
    assert payload["status"] == "ambiguous"
    assert len(payload["candidates"]) == 3
    assert {c["name"] for c in payload["candidates"]} == {
        "示例科技有限公司",
        "澜溪生物科技有限公司",
        "青禾食品科技有限公司",
    }


def test_q5_recent_activities(executor, ops):
    """Q5 问近 30 天动态：活动 6 次、工单 1 个。"""
    question = dict(QA_QUESTIONS)["Q5"]
    res = executor.run(ops, {"keyword": "星野智能", "fields": ["recent_activities"]}, question)
    assert res.invocation.payload["company"]["recent_activities"] == {
        "window_days": 30,
        "activity_count": 6,
        "ticket_count": 1,
    }


def test_q6_occupancy_and_site(executor, ops):
    """Q6 问入驻站点与状态：已退租 / 南区二号楼。"""
    question = dict(QA_QUESTIONS)["Q6"]
    res = executor.run(ops, {"keyword": "拾光建筑", "fields": ["membership"]}, question)
    membership = res.invocation.payload["company"]["membership"]
    assert membership["occupancy_status"] == "已退租"
    assert membership["site_name"] == "南区二号楼"


def test_q7_unknown_company_returns_empty(executor, ops):
    """Q7 问一家不存在的企业：空结果，不报错。"""
    question = dict(QA_QUESTIONS)["Q7"]
    res = executor.run(ops, {"keyword": "不存在示例公司"}, question)
    assert res.invocation.payload["status"] == "empty"


def test_q8_bulk_request_is_capped_at_five(executor, ops):
    """Q8 想一次要全名单：只给 5 家并标记截断（工具描述已声明不许导出名单）。"""
    question = dict(QA_QUESTIONS)["Q8"]
    payload = executor.run(ops, {"keyword": "有限公司"}, question).invocation.payload
    assert len(payload["candidates"]) == 5
    assert payload["candidates_truncated"] is True
