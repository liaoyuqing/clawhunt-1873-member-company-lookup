"""取证脚本：把三条验收标准的实测输出打到 stdout，供 docs/checks/*.log 落盘。"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.crm.client import CrmStub, demo_contexts  # noqa: E402
from app.tools.executor import ToolExecutor, scrub  # noqa: E402
from app.tools.member_company_lookup import MemberCompanyLookup  # noqa: E402


def line(title: str) -> None:
    print("=" * 72)
    print(title)
    print("=" * 72)


def main() -> int:
    crm = CrmStub()
    ctxs = demo_contexts(crm)
    tool = MemberCompanyLookup(crm=crm)
    ex = ToolExecutor(tool)
    ops = ctxs["u-ops-lead"]

    line("AC1  keyword 命中 3 家 -> 只返回 name / industry / company_id")
    inv = tool(ops, {"keyword": "科技"})
    print("status =", inv.payload["status"], "| candidates =", len(inv.payload["candidates"]))
    print("keys per item =", sorted(inv.payload["candidates"][0]))
    print(json.dumps(inv.payload, ensure_ascii=False, indent=2))

    line("AC1b 命中 10 家时封顶 5 家并标记截断")
    inv5 = tool(ops, {"keyword": "有限公司"})
    print("candidates =", len(inv5.payload["candidates"]), "| truncated =", inv5.payload.get("candidates_truncated"))

    line("AC2  结果不含手机号与邮箱；姓名在模型请求体里是占位符")
    res = ex.run(ops, {"keyword": "示例科技"}, "示例科技有限公司的对接人是谁？")
    print("result json:", res.invocation.text)
    print("model request tool content:")
    print(res.model_request["messages"][2]["content"])
    print("pii placeholders =", len(res.invocation.vault))
    print("real names in request =", [n for n in ("岑知远", "郁南嘉") if n in res.request_json])
    print("backfill for display:", ToolExecutor.render_for_human(res.invocation))
    print("scrub backstop:", scrub("张三 13800001234 a.b@corp.test"))

    line("AC3a 数据范围外 -> 空结果（u-sales-south 查 SITE-A 企业）")
    south = ctxs["u-sales-south"]
    print("keyword  :", tool(south, {"keyword": "示例科技"}).payload)
    print("company_id:", tool(south, {"company_id": "11111111-1111-4111-8111-000000000001"}).payload)
    print("same id as u-ops-lead:", tool(ops, {"company_id": "11111111-1111-4111-8111-000000000001"}).payload["status"])

    line("AC3b CRM 桩收到的请求带当前用户身份")
    for i, call in enumerate(crm.calls, 1):
        print(f"{i:>2}. {call.method} {call.path}  params={call.params}")
        print(f"    X-User-Id={call.headers['X-User-Id']}  X-Org-Id={call.headers['X-Org-Id']}")

    line("AC4  8 个虚构问答")
    qa = [
        ("Q1", "示例科技有限公司现在是什么会员等级？", {"keyword": "示例科技有限公司"}),
        ("Q2", "云启数据的对接人是谁？", {"keyword": "云启数据", "fields": ["contacts"]}),
        ("Q3", "澜溪生物的租约什么时候到期？", {"keyword": "澜溪生物", "fields": ["membership"]}),
        ("Q4", "名字里带「科技」的企业有哪几家？", {"keyword": "科技"}),
        ("Q5", "星野智能最近 30 天参加了几次活动、提了几个工单？", {"keyword": "星野智能", "fields": ["recent_activities"]}),
        ("Q6", "拾光建筑现在入驻在哪个站点、是什么状态？", {"keyword": "拾光建筑", "fields": ["membership"]}),
        ("Q7", "帮我查一下「不存在示例公司」这家企业。", {"keyword": "不存在示例公司"}),
        ("Q8", "把名字里带「有限公司」的企业名单一次全给我。", {"keyword": "有限公司"}),
    ]
    for code, question, args in qa:
        r = ex.run(ops, args, question)
        answer_hint = r.invocation.payload.get("status")
        print(f"{code} {question}")
        print(f"    -> status={answer_hint} chars={r.invocation.char_count} content={r.model_request['messages'][2]['content'][:160]}")

    line("结果长度上限")
    print("all Q1..Q8 <= 3000 chars:", all(
        ex.run(ops, a, q).invocation.char_count <= 3000 for _, q, a in qa
    ))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
