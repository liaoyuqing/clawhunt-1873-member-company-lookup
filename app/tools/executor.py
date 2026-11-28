"""工具执行器：把工具结果转成模型请求体，并负责占位符替换 / 回填。

这一层是验收标准 2 的落点：
- 执行器在把结果写进模型请求体前做一次兜底清洗（任何 11 位手机号、含 @ 的邮箱都被替换）；
- 联系人姓名在结果里已经是 [PERSON_n]，请求体里搜不到真实姓名；
- 展示层用 vault.backfill() 回填。
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from ..crm.client import CallerContext
from .member_company_lookup import MemberCompanyLookup, ToolInvocation
from .pii import PiiVault

PHONE_RE = re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")


@dataclass
class ExecutorResult:
    invocation: ToolInvocation
    model_request: dict

    @property
    def request_json(self) -> str:
        return json.dumps(self.model_request, ensure_ascii=False)


def scrub(text: str) -> tuple[str, int]:
    """兜底清洗：返回（清洗后文本, 命中次数）。"""
    text, n_phone = PHONE_RE.subn("[PHONE_REDACTED]", text)
    text, n_mail = EMAIL_RE.subn("[EMAIL_REDACTED]", text)
    return text, n_phone + n_mail


class ToolExecutor:
    """把一次工具调用包成带 PII 保护的模型请求体。"""

    def __init__(self, tool: MemberCompanyLookup, model: str = "assistant-entry") -> None:
        self.tool = tool
        self.model = model

    def run(self, ctx: CallerContext, args: dict, user_question: str = "") -> ExecutorResult:
        invocation = self.tool(ctx, args)
        safe_text, redactions = scrub(invocation.text)
        if safe_text != invocation.text:
            # 兜底命中说明上游漏了字段，这里同时把它从 payload 里抹掉
            invocation = ToolInvocation(
                payload=json.loads(safe_text),
                text=safe_text,
                vault=invocation.vault,
                truncated=invocation.truncated,
            )
        content = safe_text
        if redactions:
            content += f"\n(executor: {redactions} 处联系方式已屏蔽)"
        model_request = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": "你是会员空间平台的员工助手，只依据工具结果回答。"},
                {"role": "user", "content": user_question},
                {
                    "role": "tool",
                    "tool_call_id": "call_member_company_lookup",
                    "name": self.tool.name,
                    "content": content,
                },
            ],
            "pii_map_size": len(invocation.vault),
        }
        return ExecutorResult(invocation=invocation, model_request=model_request)

    @staticmethod
    def render_for_human(invocation: ToolInvocation) -> str:
        """展示层：把 [PERSON_n] 换回真实姓名。"""
        return invocation.vault.backfill(invocation.text)


def empty_vault() -> PiiVault:
    return PiiVault()
