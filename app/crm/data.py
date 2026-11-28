"""虚构测试数据：10 家会员企业 + 4 个站点 + 3 个演示账号。

声明：本文件中的企业名称、行业、联系人姓名、电话与邮箱均为为本工单构造的
虚构数据，不对应任何真实企业或真实个人；电话统一使用 1380000xxxx 段，
邮箱统一使用 example-fictional.test 域名，仅用于验证「结果中不得出现手机号与
邮箱」这一条验收标准（测试需要桩先返回这些字段，才能证明工具层把它们全部丢掉）。
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class ContactRecord:
    """企业联系人。phone/email 只存在于 CRM 侧，工具层永不外传。"""

    name: str
    title: str
    phone: str
    email: str


@dataclass(frozen=True)
class CompanyRecord:
    company_id: str
    name: str
    short_name: str
    industry: str
    site_code: str
    site_name: str
    membership_level: str
    occupancy_status: str
    lease_end_month: str
    owner_role: str
    contacts: tuple[ContactRecord, ...] = field(default=())
    recent_activity_count: int = 0
    recent_ticket_count: int = 0


SITES: dict[str, str] = {
    "SITE-A": "北区一号楼",
    "SITE-B": "南区二号楼",
    "SITE-C": "东区三号楼",
    "SITE-D": "西区四号楼",
}


def build_records() -> tuple[CompanyRecord, ...]:
    """构造 10 家虚构会员企业。company_id 为合法 UUID 字面量，便于入参校验。"""
    return (
        CompanyRecord(
            company_id="11111111-1111-4111-8111-000000000001",
            name="示例科技有限公司",
            short_name="示例科技",
            industry="企业软件与信息服务",
            site_code="SITE-A",
            site_name=SITES["SITE-A"],
            membership_level="金卡会员",
            occupancy_status="在驻",
            lease_end_month="2027-03",
            owner_role="招商经理",
            contacts=(
                ContactRecord("岑知远", "行政负责人", "13800000001", "contact01@example-fictional.test"),
                ContactRecord("郁南嘉", "财务对接人", "13800000002", "contact02@example-fictional.test"),
            ),
            recent_activity_count=4,
            recent_ticket_count=2,
        ),
        CompanyRecord(
            company_id="11111111-1111-4111-8111-000000000002",
            name="云启数据服务有限公司",
            short_name="云启数据",
            industry="大数据与云计算",
            site_code="SITE-A",
            site_name=SITES["SITE-A"],
            membership_level="钻石会员",
            occupancy_status="在驻",
            lease_end_month="2026-12",
            owner_role="客户成功经理",
            contacts=(ContactRecord("俞晚舟", "技术负责人", "13800000003", "contact03@example-fictional.test"),),
            recent_activity_count=9,
            recent_ticket_count=3,
        ),
        CompanyRecord(
            company_id="11111111-1111-4111-8111-000000000003",
            name="云舟文化传媒有限公司",
            short_name="云舟文化",
            industry="文化传媒与内容制作",
            site_code="SITE-A",
            site_name=SITES["SITE-A"],
            membership_level="银卡会员",
            occupancy_status="在驻",
            lease_end_month="2028-06",
            owner_role="招商专员",
            contacts=(ContactRecord("简牧之", "总经理助理", "13800000004", "contact04@example-fictional.test"),),
            recent_activity_count=2,
            recent_ticket_count=0,
        ),
        CompanyRecord(
            company_id="11111111-1111-4111-8111-000000000004",
            name="云岭供应链管理有限公司",
            short_name="云岭供应链",
            industry="供应链与物流",
            site_code="SITE-A",
            site_name=SITES["SITE-A"],
            membership_level="金卡会员",
            occupancy_status="装修中",
            lease_end_month="2029-01",
            owner_role="招商经理",
            contacts=(ContactRecord("商衡", "运营负责人", "13800000005", "contact05@example-fictional.test"),),
            recent_activity_count=1,
            recent_ticket_count=4,
        ),
        CompanyRecord(
            company_id="11111111-1111-4111-8111-000000000005",
            name="星野智能装备有限公司",
            short_name="星野智能",
            industry="智能制造装备",
            site_code="SITE-A",
            site_name=SITES["SITE-A"],
            membership_level="银卡会员",
            occupancy_status="在驻",
            lease_end_month="2027-09",
            owner_role="客户成功经理",
            contacts=(ContactRecord("邬其昌", "研发负责人", "13800000006", "contact06@example-fictional.test"),),
            recent_activity_count=6,
            recent_ticket_count=1,
        ),
        CompanyRecord(
            company_id="11111111-1111-4111-8111-000000000006",
            name="创想信息技术有限公司",
            short_name="创想信息",
            industry="信息技术服务",
            site_code="SITE-A",
            site_name=SITES["SITE-A"],
            membership_level="金卡会员",
            occupancy_status="在驻",
            lease_end_month="2027-05",
            owner_role="招商专员",
            contacts=(ContactRecord("阮时雨", "项目负责人", "13800000007", "contact07@example-fictional.test"),),
            recent_activity_count=5,
            recent_ticket_count=2,
        ),
        CompanyRecord(
            company_id="11111111-1111-4111-8111-000000000007",
            name="澜溪生物科技有限公司",
            short_name="澜溪生物",
            industry="生物医药",
            site_code="SITE-B",
            site_name=SITES["SITE-B"],
            membership_level="钻石会员",
            occupancy_status="在驻",
            lease_end_month="2026-11",
            owner_role="客户成功经理",
            contacts=(ContactRecord("闻人澈", "实验室负责人", "13800000008", "contact08@example-fictional.test"),),
            recent_activity_count=7,
            recent_ticket_count=1,
        ),
        CompanyRecord(
            company_id="11111111-1111-4111-8111-000000000008",
            name="拾光建筑设计有限公司",
            short_name="拾光建筑",
            industry="建筑与空间设计",
            site_code="SITE-B",
            site_name=SITES["SITE-B"],
            membership_level="普通会员",
            occupancy_status="已退租",
            lease_end_month="2026-08",
            owner_role="招商专员",
            contacts=(ContactRecord("谭砚", "设计总监", "13800000009", "contact09@example-fictional.test"),),
            recent_activity_count=0,
            recent_ticket_count=5,
        ),
        CompanyRecord(
            company_id="11111111-1111-4111-8111-000000000009",
            name="恒屹新能源有限公司",
            short_name="恒屹新能源",
            industry="新能源与储能",
            site_code="SITE-B",
            site_name=SITES["SITE-B"],
            membership_level="银卡会员",
            occupancy_status="在驻",
            lease_end_month="2028-02",
            owner_role="招商经理",
            contacts=(ContactRecord("郗文彦", "政府事务负责人", "13800000010", "contact10@example-fictional.test"),),
            recent_activity_count=3,
            recent_ticket_count=2,
        ),
        CompanyRecord(
            company_id="11111111-1111-4111-8111-000000000010",
            name="青禾食品科技有限公司",
            short_name="青禾食品",
            industry="食品科技",
            site_code="SITE-B",
            site_name=SITES["SITE-B"],
            membership_level="普通会员",
            occupancy_status="在驻",
            lease_end_month="2027-07",
            owner_role="招商专员",
            contacts=(ContactRecord("楼见川", "供应链负责人", "13800000011", "contact11@example-fictional.test"),),
            recent_activity_count=2,
            recent_ticket_count=1,
        ),
    )


COMPANY_RECORDS: tuple[CompanyRecord, ...] = build_records()

# 按站点的企业归属；IAM 侧据此推导当前账号的数据范围。
SITE_MEMBERSHIP: dict[str, tuple[str, ...]] = {
    code: tuple(r.company_id for r in COMPANY_RECORDS if r.site_code == code)
    for code in SITES
}
