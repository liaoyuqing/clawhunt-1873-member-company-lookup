"""member_company_lookup：会员企业档案与联系人摘要查询（只读工具）。

设计要点：
1) 结果两层：keyword 命中多家 → 候选三元组（名称、行业、company_id）；命中一家 → 详情。
2) 详情按 fields 裁剪，contacts 只出姓名与职务，手机号与邮箱在工具层就被丢弃。
3) 姓名经 PiiVault 换成 [PERSON_n]，模型请求体里不存在真实姓名。
4) 结果整体不超过 3000 字，超限按 recent_activities → contacts 顺序降级并置 truncated。
5) 每次调用都以当前用户身份打到 CRM 桩，数据范围外一律空结果。
"""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field

from ..crm.client import CallerContext, CrmStub
from .pii import PiiVault
from .schema import FIELD_KEYS, PARAMETERS_SCHEMA, RESULT_SCHEMA, TOOL_DESCRIPTION

TOOL_NAME = "member_company_lookup"
MAX_CANDIDATES = 5
MAX_RESULT_CHARS = 3000
RECENT_WINDOW_DAYS = 30


@dataclass
class ToolInvocation:
    """一次工具调用的产物。text 是模型看到的那份 JSON。"""

    payload: dict
    text: str
    vault: PiiVault
    truncated: bool = False

    @property
    def char_count(self) -> int:
        return len(self.text)


@dataclass
class MemberCompanyLookup:
    """只读工具实现。持有 CRM 桩，本身不落库、不写外部系统。"""

    crm: CrmStub
    name: str = TOOL_NAME
    read_only: bool = True
    description: str = TOOL_DESCRIPTION
    parameters_schema: dict = field(default_factory=lambda: PARAMETERS_SCHEMA)
    result_schema: dict = field(default_factory=lambda: RESULT_SCHEMA)

    # --- 入参校验 ---
    @staticmethod
    def validate_args(args: dict) -> dict:
        if not isinstance(args, dict):
            raise ValueError("参数必须是对象")
        unknown = set(args) - {"keyword", "company_id", "fields"}
        if unknown:
            raise ValueError(f"未知参数: {sorted(unknown)}")
        keyword = args.get("keyword")
        company_id = args.get("company_id")
        if (keyword is None) == (company_id is None):
            raise ValueError("keyword 与 company_id 必须二选一")
        if keyword is not None:
            if not isinstance(keyword, str):
                raise ValueError("keyword 必须是字符串")
            keyword = keyword.strip()
            if not 2 <= len(keyword) <= 50:
                raise ValueError("keyword 长度须为 2–50 字")
        if company_id is not None:
            try:
                uuid.UUID(str(company_id))
            except (ValueError, AttributeError, TypeError) as exc:
                raise ValueError("company_id 必须是 UUID") from exc
            company_id = str(company_id).lower()
        fields_arg = args.get("fields")
        if fields_arg is None:
            fields_norm = list(FIELD_KEYS)
        else:
            if not isinstance(fields_arg, list) or not fields_arg:
                raise ValueError("fields 必须是非空数组")
            bad = [f for f in fields_arg if f not in FIELD_KEYS]
            if bad:
                raise ValueError(f"fields 含未知区块: {bad}")
            # 去重且保持既有顺序，结果稳定可断言
            fields_norm = [f for f in FIELD_KEYS if f in fields_arg]
        return {"keyword": keyword, "company_id": company_id, "fields": fields_norm}

    # --- 主入口 ---
    def __call__(self, ctx: CallerContext, args: dict) -> ToolInvocation:
        try:
            clean = self.validate_args(args)
        except ValueError as exc:
            return self._error("invalid_arguments", str(exc))
        if not ctx or not ctx.user_id:
            return self._error("missing_identity", "调用缺少当前用户身份，拒绝执行")

        if clean["company_id"] is not None:
            return self._by_company_id(ctx, clean)
        return self._by_keyword(ctx, clean)

    # --- 两条查询路径 ---
    def _by_keyword(self, ctx: CallerContext, clean: dict) -> ToolInvocation:
        keyword = clean["keyword"]
        rows = self.crm.search_companies(keyword, ctx, limit=MAX_CANDIDATES + 1)
        if not rows:
            return self._payload({"status": "empty", "candidates": []}, PiiVault())
        if len(rows) == 1:
            return self._detail(rows[0], clean["fields"], PiiVault())
        candidates = [
            {
                "name": row["name"],
                "industry": row["industry"],
                "company_id": row["company_id"],
            }
            for row in rows[:MAX_CANDIDATES]
        ]
        body = {"status": "ambiguous", "candidates": candidates}
        if len(rows) > MAX_CANDIDATES:
            body["candidates_truncated"] = True
        return self._payload(body, PiiVault())

    def _by_company_id(self, ctx: CallerContext, clean: dict) -> ToolInvocation:
        row = self.crm.get_company(clean["company_id"], ctx)
        if row is None:
            # 越权与不存在同形，避免泄露对象存在性
            return self._payload({"status": "empty", "candidates": []}, PiiVault())
        return self._detail(row, clean["fields"], PiiVault())

    # --- 详情组装 ---
    def _detail(self, row: dict, fields: list[str], vault: PiiVault) -> ToolInvocation:
        company: dict = {"company_id": row["company_id"], "name": row["name"]}
        if "basic" in fields:
            company["basic"] = {"short_name": row["short_name"], "industry": row["industry"]}
        if "membership" in fields:
            company["membership"] = {
                "membership_level": row["membership_level"],
                "occupancy_status": row["occupancy_status"],
                "site_name": row["site_name"],
                "lease_end_month": row["lease_end_month"],
                "owner_role": row["owner_role"],
            }
        if "contacts" in fields:
            company["contacts"] = [
                {"name": vault.token_for(c["name"]), "title": c["title"]}
                for c in row["contacts"]
            ]
        if "recent_activities" in fields:
            company["recent_activities"] = {
                "window_days": RECENT_WINDOW_DAYS,
                "activity_count": row["recent_activity_count"],
                "ticket_count": row["recent_ticket_count"],
            }
        return self._payload({"status": "resolved", "company": company}, vault)

    # --- 序列化与长度控制 ---
    def _payload(self, body: dict, vault: PiiVault) -> ToolInvocation:
        return self._fit(body, vault)

    @staticmethod
    def _dumps(body: dict) -> str:
        return json.dumps(body, ensure_ascii=False, separators=(",", ":"), sort_keys=False)

    def _fit(self, body: dict, vault: PiiVault) -> ToolInvocation:
        """超出 3000 字时按 recent_activities → contacts 顺序降级，置 truncated。"""
        text = self._dumps(body)
        truncated = False
        company = body.get("company")
        for key in ("recent_activities", "contacts"):
            if len(text) <= MAX_RESULT_CHARS:
                break
            if isinstance(company, dict) and key in company:
                company.pop(key)
                truncated = True
                text = self._dumps(body)
        if len(text) > MAX_RESULT_CHARS:
            raise ValueError(f"工具结果超过 {MAX_RESULT_CHARS} 字上限且无可降级区块")
        if truncated:
            body["truncated"] = True
            text = self._dumps(body)
        return ToolInvocation(payload=body, text=text, vault=vault, truncated=truncated)

    def _error(self, code: str, message: str) -> ToolInvocation:
        body = {"status": "error", "error": {"code": code, "message": message}}
        text = self._dumps(body)
        return ToolInvocation(payload=body, text=text, vault=PiiVault())
