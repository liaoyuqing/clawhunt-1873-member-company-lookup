"""联系人姓名的占位符替换与回填。

规则（对应验收标准 2）：
- 联系人姓名在工具结果里只以 [PERSON_n] 出现，真实姓名留在执行器的 PiiVault 里；
- 手机号与邮箱根本不进入工具结果，也不进占位符表；
- 展示时由前端调用 backfill() 把占位符换回真实姓名。
"""

from __future__ import annotations

import re

TOKEN_RE = re.compile(r"\[PERSON_(\d+)\]")


class PiiVault:
    """单次工具调用内的姓名占位符表。跨调用不复用，避免编号串味。"""

    def __init__(self) -> None:
        self._by_name: dict[str, str] = {}
        self._by_token: dict[str, str] = {}

    def token_for(self, name: str) -> str:
        """同名返回同一个编号，不同名按首次出现顺序递增。"""
        existing = self._by_name.get(name)
        if existing is not None:
            return existing
        token = f"[PERSON_{len(self._by_name) + 1}]"
        self._by_name[name] = token
        self._by_token[token] = name
        return token

    def backfill(self, text: str) -> str:
        """把占位符换回真实姓名（仅用于展示层）。"""
        return TOKEN_RE.sub(lambda m: self._by_token.get(m.group(0), m.group(0)), text)

    def as_map(self) -> dict[str, str]:
        """占位符 -> 姓名。只给展示层，不进模型请求体。"""
        return dict(self._by_token)

    def __len__(self) -> int:
        return len(self._by_token)
