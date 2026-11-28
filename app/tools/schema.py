"""工具的参数 schema 与结果 schema。

联系人姓名字段带 "x-pii": true 扩展关键字，由工具执行器（executor）识别后
替换为 [PERSON_n] 再交给模型；这是验收标准 2 的机制来源。
"""

from __future__ import annotations

FIELD_KEYS: tuple[str, ...] = ("basic", "membership", "contacts", "recent_activities")


PARAMETERS_SCHEMA: dict = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "keyword": {
            "type": "string",
            "minLength": 2,
            "maxLength": 50,
            "description": "企业全称或简称片段，2–50 字；与 company_id 二选一。",
        },
        "company_id": {
            "type": "string",
            "format": "uuid",
            "description": "企业唯一标识；与 keyword 二选一。",
        },
        "fields": {
            "type": "array",
            "items": {"type": "string", "enum": list(FIELD_KEYS)},
            "uniqueItems": True,
            "description": "需要的详情区块；省略时四块全给。",
        },
    },
    "oneOf": [
        {"required": ["keyword"], "not": {"required": ["company_id"]}},
        {"required": ["company_id"], "not": {"required": ["keyword"]}},
    ],
}


RESULT_SCHEMA: dict = {
    "type": "object",
    "properties": {
        "status": {"type": "string", "enum": ["resolved", "ambiguous", "empty", "error"]},
        "candidates": {
            "type": "array",
            "maxItems": 5,
            "description": "keyword 命中多家时的候选列表；每项只含三个字段。",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["name", "industry", "company_id"],
                "properties": {
                    "name": {"type": "string"},
                    "industry": {"type": "string"},
                    "company_id": {"type": "string", "format": "uuid"},
                },
            },
        },
        "company": {
            "type": "object",
            "description": "单家详情；仅在 status=resolved 时出现。字段按 fields 裁剪。",
            "properties": {
                "company_id": {"type": "string", "format": "uuid"},
                "name": {"type": "string"},
                "basic": {
                    "type": "object",
                    "properties": {
                        "short_name": {"type": "string"},
                        "industry": {"type": "string"},
                    },
                },
                "membership": {
                    "type": "object",
                    "properties": {
                        "membership_level": {"type": "string"},
                        "occupancy_status": {"type": "string"},
                        "site_name": {"type": "string"},
                        "lease_end_month": {"type": "string"},
                        "owner_role": {"type": "string"},
                    },
                },
                "contacts": {
                    "type": "array",
                    "maxItems": 10,
                    "description": "只含姓名与职务；手机号与邮箱不返回。",
                    "items": {
                        "type": "object",
                        "additionalProperties": False,
                        "required": ["name", "title"],
                        "properties": {
                            "name": {"type": "string", "x-pii": True, "description": "联系人姓名，执行器替换为 [PERSON_n]。"},
                            "title": {"type": "string"},
                        },
                    },
                },
                "recent_activities": {
                    "type": "object",
                    "properties": {
                        "window_days": {"type": "integer"},
                        "activity_count": {"type": "integer"},
                        "ticket_count": {"type": "integer"},
                    },
                },
            },
        },
        "error": {
            "type": "object",
            "properties": {
                "code": {"type": "string"},
                "message": {"type": "string"},
            },
        },
    },
    "required": ["status"],
}


TOOL_DESCRIPTION: str = (
    "查询单个会员企业的档案与联系人摘要（只读）。用于回答「某企业现在是什么会员等级」"
    "「这家企业的对接人是谁」这类问题。keyword 为企业全称或简称片段（2–50 字），"
    "与 company_id 二选一；命中多家时最多返回 5 家的名称、行业与 company_id，"
    "需要请用户先选定一家再查详情。单家详情含会员等级、入驻状态、所在站点、"
    "租约到期月份、我方负责人角色、联系人（只有姓名与职务）与近 30 天活动参与次数、"
    "工单数量。限制：不能用于导出名单或批量列举会员企业，单次调用最多查询 5 家；"
    "不做跨企业聚合、不做联系方式查询（手机号与邮箱不在本工具返回范围内）。"
)
