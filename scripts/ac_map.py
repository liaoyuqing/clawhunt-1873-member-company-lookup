"""生成 docs/checks/ac-map.log：测试文件 -> 验收标准 -> 用例数（现算，不手写）。"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

AC_MAP = {
    "tests/test_ac1_candidates.py": "AC1 候选三元组",
    "tests/test_ac2_pii.py": "AC2 无手机号邮箱 / 姓名占位符",
    "tests/test_ac3_scope.py": "AC3 数据范围 / 身份透传",
    "tests/test_ac4_qa.py": "AC4 8 个虚构问答",
    "tests/test_contract.py": "契约：schema / 描述 / 长度 / 注册表 / 只读",
    "tests/test_api.py": "调试路由冒烟",
}


def main() -> int:
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "--collect-only"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    counts: dict[str, int] = {}
    for line in proc.stdout.splitlines():
        m = re.match(r"(tests[/\\][\w]+\.py):\s*(\d+)\s*$", line.strip())
        if m:
            counts[m.group(1).replace("\\", "/")] = int(m.group(2))
    total = sum(counts.values())
    print("测试文件 -> 覆盖的验收标准 -> 用例数")
    print("-" * 64)
    for path in sorted(counts):
        print(f"{path:<30} {AC_MAP.get(path, '-'):<34} {counts[path]}")
    print("-" * 64)
    print(f"测试文件数: {len(counts)}   用例总数: {total}")
    print(f"pytest collect 退出码: {proc.returncode}")
    return 0 if counts and proc.returncode == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
