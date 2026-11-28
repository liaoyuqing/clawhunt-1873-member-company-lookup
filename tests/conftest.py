"""pytest 夹具：CRM 桩 + 三个演示身份 + 执行器。"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.crm.client import CrmStub, demo_contexts  # noqa: E402
from app.tools.executor import ToolExecutor  # noqa: E402
from app.tools.member_company_lookup import MemberCompanyLookup  # noqa: E402


@pytest.fixture()
def crm() -> CrmStub:
    return CrmStub()


@pytest.fixture()
def contexts(crm: CrmStub) -> dict:
    return demo_contexts(crm)


@pytest.fixture()
def north(contexts: dict):
    return contexts["u-sales-north"]


@pytest.fixture()
def south(contexts: dict):
    return contexts["u-sales-south"]


@pytest.fixture()
def ops(contexts: dict):
    return contexts["u-ops-lead"]


@pytest.fixture()
def tool(crm: CrmStub) -> MemberCompanyLookup:
    return MemberCompanyLookup(crm=crm)


@pytest.fixture()
def executor(tool: MemberCompanyLookup) -> ToolExecutor:
    return ToolExecutor(tool)
