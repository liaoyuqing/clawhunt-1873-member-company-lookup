"""CRM 接口桩：S2-CRM 企业查询与详情（本单先用桩）。"""

from .client import CrmCall, CrmStub
from .data import COMPANY_RECORDS, SITES, build_records

__all__ = ["CrmCall", "CrmStub", "COMPANY_RECORDS", "SITES", "build_records"]
