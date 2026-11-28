"""CRM 接口桩（S2-CRM 对接点）。

真实实现里这两个方法会走 CRM 服务的 HTTP 接口；本工单按需求「先用接口桩」
以内存数据实现，并把每一次调用的身份、路径、参数都记录下来，供测试断言
「CRM 桩收到的请求带当前用户身份」。

对接点：
- GET /crm/companies?keyword=&limit=     企业模糊查询（按名称/简称）
- GET /crm/companies/{company_id}       企业详情（会员、租约、联系人、近 30 天动态）
两个接口都要求 Authorization 与 X-User-Id，服务端按 IAM 的数据范围过滤；
越权对象一律按「不存在」处理，不返回 403 细节，避免泄露对象存在性。
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .data import COMPANY_RECORDS, SITE_MEMBERSHIP, CompanyRecord


class ScopeError(PermissionError):
    """调用方不满足前置条件（例如缺少身份）时抛出。"""


@dataclass(frozen=True)
class CallerContext:
    """当前用户身份。由 IAM 下发，工具层原样带到 CRM 请求头。"""

    user_id: str
    org_id: str
    roles: tuple[str, ...] = ()
    site_codes: tuple[str, ...] = ()
    allowed_company_ids: frozenset[str] = frozenset()


@dataclass(frozen=True)
class CrmCall:
    """一次出站调用的记录，测试据此断言身份透传。"""

    method: str
    path: str
    params: dict[str, str]
    headers: dict[str, str]


@dataclass
class CrmStub:
    """CRM 企业查询与详情的内存实现。"""

    records: tuple[CompanyRecord, ...] = COMPANY_RECORDS
    calls: list[CrmCall] = field(default_factory=list)

    # --- 内部 ---
    def _headers_for(self, ctx: CallerContext) -> dict[str, str]:
        if not ctx or not ctx.user_id:
            raise ScopeError("CRM 调用缺少当前用户身份")
        return {
            "Authorization": f"Bearer svc-token-for-{ctx.user_id}",
            "X-User-Id": ctx.user_id,
            "X-Org-Id": ctx.org_id,
            "Accept": "application/json",
        }

    def _record(self, method: str, path: str, params: dict[str, str], ctx: CallerContext) -> None:
        self.calls.append(
            CrmCall(method=method, path=path, params=dict(params), headers=self._headers_for(ctx))
        )

    def _in_scope(self, record: CompanyRecord, ctx: CallerContext) -> bool:
        if ctx.allowed_company_ids:
            return record.company_id in ctx.allowed_company_ids
        if ctx.site_codes:
            return record.site_code in ctx.site_codes
        return False

    # --- 对外的两个接口 ---
    def search_companies(self, keyword: str, ctx: CallerContext, limit: int = 20) -> list[dict]:
        """按名称或简称模糊查询；返回的是 CRM 内部完整视图，由工具层裁剪。"""
        self._record("GET", "/crm/companies", {"keyword": keyword, "limit": str(limit)}, ctx)
        needle = keyword.strip().lower()
        hits: list[dict] = []
        for record in self.records:
            if needle not in record.name.lower() and needle not in record.short_name.lower():
                continue
            if not self._in_scope(record, ctx):
                continue
            hits.append(self._full_view(record))
            if len(hits) >= limit:
                break
        return hits

    def get_company(self, company_id: str, ctx: CallerContext) -> dict | None:
        """按 id 取详情；数据范围外的对象返回 None（等价于不存在）。"""
        self._record("GET", f"/crm/companies/{company_id}", {}, ctx)
        for record in self.records:
            if record.company_id != company_id:
                continue
            if not self._in_scope(record, ctx):
                return None
            return self._full_view(record)
        return None

    @staticmethod
    def _full_view(record: CompanyRecord) -> dict:
        return {
            "company_id": record.company_id,
            "name": record.name,
            "short_name": record.short_name,
            "industry": record.industry,
            "site_code": record.site_code,
            "site_name": record.site_name,
            "membership_level": record.membership_level,
            "occupancy_status": record.occupancy_status,
            "lease_end_month": record.lease_end_month,
            "owner_role": record.owner_role,
            "contacts": [
                {"name": c.name, "title": c.title, "phone": c.phone, "email": c.email}
                for c in record.contacts
            ],
            "recent_activity_count": record.recent_activity_count,
            "recent_ticket_count": record.recent_ticket_count,
        }


def demo_contexts(stub: CrmStub) -> dict[str, CallerContext]:
    """三个演示账号：两个按站点分权，一个全局。"""
    all_ids = frozenset(r.company_id for r in stub.records)
    return {
        "u-sales-north": CallerContext(
            user_id="u-sales-north",
            org_id="org-demo-0001",
            roles=("sales",),
            site_codes=("SITE-A",),
            allowed_company_ids=frozenset(SITE_MEMBERSHIP["SITE-A"]),
        ),
        "u-sales-south": CallerContext(
            user_id="u-sales-south",
            org_id="org-demo-0001",
            roles=("sales",),
            site_codes=("SITE-B",),
            allowed_company_ids=frozenset(SITE_MEMBERSHIP["SITE-B"]),
        ),
        "u-ops-lead": CallerContext(
            user_id="u-ops-lead",
            org_id="org-demo-0001",
            roles=("ops_lead",),
            site_codes=tuple(SITE_MEMBERSHIP),
            allowed_company_ids=all_ids,
        ),
    }
