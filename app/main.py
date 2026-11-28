"""FastAPI 入口：把只读工具挂成可供验收的调试路由。

本单交付的是「工具 + 注册 + CRM 桩」，不是完整的员工助手；这里的路由只服务验收，
真实链路里由助手运行时调用同一套 MemberCompanyLookup / ToolExecutor。

身份来源（安全约束）：路由**不接受任何来自请求体的身份**，也不读任何身份请求头。
当前用户身份只能来自环境变量 MEMBER_LOOKUP_DEMO_USER（缺省 u-sales-north），
真实部署时该值由 IAM 下发的会话上下文替换，请求方无法通过参数提权或冒充他人。
"""

from __future__ import annotations

import os

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from .crm.client import CrmStub, demo_contexts
from .tools.executor import ToolExecutor
from .tools.registry import default_registry

app = FastAPI(title="member-company-lookup", version="1.0.0")

_stub = CrmStub()
_registry = default_registry(_stub)
_contexts = demo_contexts(_stub)

ENV_DEMO_USER = "MEMBER_LOOKUP_DEMO_USER"
DEFAULT_DEMO_USER = "u-sales-north"


def current_user_id() -> str:
    """解析当前用户身份：只认服务端环境变量，不接受请求方指定。"""
    return os.environ.get(ENV_DEMO_USER, DEFAULT_DEMO_USER).strip() or DEFAULT_DEMO_USER


class LookupRequest(BaseModel):
    keyword: str | None = Field(default=None, description="企业名称或简称，2–50 字")
    company_id: str | None = Field(default=None, description="企业 id，与 keyword 二选一")
    fields: list[str] | None = Field(default=None, description="要返回的区块")


@app.get("/healthz")
def healthz() -> dict:
    return {"status": "ok", "tool": "member_company_lookup"}


@app.get("/tools")
def list_tools() -> dict:
    return {
        "tools": _registry.model_tools(),
        "read_only": True,
        "max_rows_per_call": 5,
        "max_result_chars": 3000,
    }


@app.get("/demo/users")
def demo_users() -> dict:
    """只列出可用的演示账号名，用于验收时切换环境变量；不返回任何身份凭据。"""
    return {"available": sorted(_contexts), "active": current_user_id(), "source": "env:" + ENV_DEMO_USER}


@app.post("/tools/member_company_lookup")
def call_tool(body: LookupRequest) -> dict:
    user_id = current_user_id()
    ctx = _contexts.get(user_id)
    if ctx is None:
        raise HTTPException(status_code=500, detail="服务端配置的身份不可用，请联系管理员")
    executor = ToolExecutor(_registry.get("member_company_lookup"))
    result = executor.run(ctx, body.model_dump(exclude_none=True))
    return {
        "status": result.invocation.payload.get("status"),
        "result": result.invocation.payload,
        "result_chars": result.invocation.char_count,
        "truncated": result.invocation.truncated,
        "pii_placeholders": len(result.invocation.vault),
        "model_request_preview": result.model_request["messages"][2]["content"],
    }
