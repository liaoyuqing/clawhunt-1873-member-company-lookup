"""FastAPI 入口：把只读工具挂成可供工作台调试的两个路由。

本单交付的是「工具 + 注册 + CRM 桩」，不是完整的员工助手；这里只提供
便于验收的调试路由（列出工具、直接调用一次），真实链路里由助手运行时调用同一套
MemberCompanyLookup / ToolExecutor。

身份来源：真实环境中当前用户身份由 IAM 下发的会话上下文给出；调试路由为了
可复现，允许用 X-Debug-User 指定演示账号，未指定时默认 u-sales-north。
"""

from __future__ import annotations

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from .crm.client import CrmStub, demo_contexts
from .tools.executor import ToolExecutor
from .tools.registry import default_registry

app = FastAPI(title="member-company-lookup", version="1.0.0")

_stub = CrmStub()
_registry = default_registry(_stub)
_contexts = demo_contexts(_stub)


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


@app.post("/tools/member_company_lookup")
def call_tool(body: LookupRequest, x_debug_user: str = Header(default="u-sales-north")) -> dict:
    ctx = _contexts.get(x_debug_user)
    if ctx is None:
        raise HTTPException(status_code=400, detail=f"未知演示账号: {x_debug_user}")
    executor = ToolExecutor(_registry.get("member_company_lookup"))
    args = body.model_dump(exclude_none=True)
    result = executor.run(ctx, args)
    return {
        "status": result.invocation.payload.get("status"),
        "result": result.invocation.payload,
        "result_chars": result.invocation.char_count,
        "truncated": result.invocation.truncated,
        "pii_placeholders": len(result.invocation.vault),
        "model_request_preview": result.model_request["messages"][2]["content"],
    }
