"""工具注册表：把 member_company_lookup 以只读工具的形式登记给 AI 助手入口。"""

from __future__ import annotations

from dataclasses import dataclass, field

from ..crm.client import CrmStub
from .member_company_lookup import MemberCompanyLookup


@dataclass(frozen=True)
class ToolSpec:
    """注册给模型的工具描述（对应 function calling 的 tool 定义）。"""

    name: str
    description: str
    parameters_schema: dict
    result_schema: dict
    read_only: bool = True
    export_forbidden: bool = True
    max_rows_per_call: int = 5

    def as_model_tool(self) -> dict:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters_schema,
            },
        }


@dataclass
class ToolRegistry:
    """极简注册表：名字 -> 实现 + 描述。本单只有一个工具。"""

    _impls: dict = field(default_factory=dict)
    _specs: dict = field(default_factory=dict)

    def register(self, impl: MemberCompanyLookup) -> ToolSpec:
        spec = ToolSpec(
            name=impl.name,
            description=impl.description,
            parameters_schema=impl.parameters_schema,
            result_schema=impl.result_schema,
            read_only=impl.read_only,
        )
        self._impls[impl.name] = impl
        self._specs[impl.name] = spec
        return spec

    def get(self, name: str) -> MemberCompanyLookup:
        if name not in self._impls:
            raise KeyError(f"未注册的工具: {name}")
        return self._impls[name]

    def spec(self, name: str) -> ToolSpec:
        return self._specs[name]

    def names(self) -> list[str]:
        return sorted(self._impls)

    def model_tools(self) -> list[dict]:
        """交给模型的一组 tool 定义。"""
        return [self._specs[n].as_model_tool() for n in self.names()]


def default_registry(crm: CrmStub | None = None) -> ToolRegistry:
    """装配默认注册表（CRM 桩按需注入，便于测试替换）。"""
    registry = ToolRegistry()
    registry.register(MemberCompanyLookup(crm=crm or CrmStub()))
    return registry
