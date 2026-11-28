# member_company_lookup — 会员企业档案与联系人摘要查询（只读工具）

AI 员工助手入口的一个只读工具：回答「某企业现在是什么会员等级」「这家企业的对接人是谁」
这类问题。命中多家时先给候选三元组让模型请用户选定，命中一家给详情；联系人只出姓名与
职务，姓名在模型请求体里是 `[PERSON_n]` 占位符，展示时回填。

本仓库是单个工单的独立可运行工程，不依赖平台的其它服务：CRM 与身份都用可替换的实现，
全部数据为虚构构造，不含任何真实企业或个人信息。

## 1. 依赖与运行环境

**需要**：Python 3.11+（实测 3.11.9）、FastAPI、Pydantic v2、pytest。`requirements.txt` 给的是兼容区间（如 `fastapi>=0.110,<1.0`），不是固定版本；本次实测环境实际安装的是 fastapi 0.136.1 / pydantic 2.14.4 / httpx 0.28.1 / pytest 9.2.0，区间内任意发行版都应能跑通同一套用例。
**不需要**：PostgreSQL / Redis / pgvector / Alembic / 任何外部账号或密钥 / 任何网络访问。
本单按需求使用 CRM 接口桩（`app/crm/client.py`），没有数据库连接，也没有境外服务调用。

```bash
python -m venv .venv && .venv/Scripts/activate      # Windows；Linux/macOS 用 source .venv/bin/activate
pip install -r requirements.txt
```

安装后应看到 `Successfully installed fastapi-0.136.1 pydantic-2.14.4 ...`（版本以 requirements.txt 为准）。

### 跑测试

```bash
python -m pytest
```

预期输出（实测）：

```text
55 passed in 0.68s
```

### 起调试路由（可选，仅为验收方便）

```bash
python -m uvicorn app.main:app --port 8000
```

预期：`Uvicorn running on http://127.0.0.1:8000`。三个可用路由：

| 方法与路径 | 用途 |
| --- | --- |
| `GET /healthz` | 存活检查，返回 `{"status":"ok","tool":"member_company_lookup"}` |
| `GET /tools` | 列出注册给模型的工具定义与限制（只读、单次 5 家、3000 字） |
| `GET /demo/users` | 列出可用的演示账号名与当前生效账号（不含任何凭据） |
| `POST /tools/member_company_lookup` | 直接调一次工具；身份取服务端环境变量，请求方无法指定 |

```bash
curl -s -X POST http://127.0.0.1:8000/tools/member_company_lookup \
  -H "Content-Type: application/json" \
  -d "{\"keyword\":\"科技\"}"
```

预期 `status=ambiguous` 且 `candidates` 恰有 3 项，每项只有 `name / industry / company_id`。

### 一键取证

```bash
python scripts/demo.py
```

把四条验收标准的实测输出打到 stdout（已存 `docs/checks/ac-demo.log`）。

## 2. 工程结构

```text
app/
  crm/data.py                    10 家虚构企业 + 4 个站点 + 站点归属
  crm/client.py                  CRM 接口桩：search_companies / get_company，记录每次调用的身份头
  tools/schema.py                参数 schema、结果 schema（联系人姓名带 x-pii=true）、工具描述
  tools/member_company_lookup.py 工具实现：参数校验、候选/详情两态、字段裁剪、3000 字上限
  tools/pii.py                   占位符分配与回填（PiiVault）
  tools/executor.py              执行器：生成模型请求体、手机号/邮箱兜底清洗
  tools/registry.py              注册表：把工具以只读形式登记，产出 model_tools()
  main.py                        FastAPI 调试路由
tests/                           6 个测试文件 + conftest
scripts/demo.py                  取证脚本
docs/checks/                     测试与取证日志
```

## 3. 与其它工单的对接点

按需求「依赖其他工单的接口时用接口桩或 mock 先行」，本单替身与真实实现的边界如下：

| 依赖 | 本单实现 | 真实对接点 |
| --- | --- | --- |
| S2-CRM 企业查询 | `CrmStub.search_companies(keyword, ctx, limit)` | `GET /crm/companies?keyword=&limit=`，返回完整企业视图 |
| S2-CRM 企业详情 | `CrmStub.get_company(company_id, ctx)` | `GET /crm/companies/{company_id}`，含会员、租约、联系人、近 30 天动态 |
| S2-IAM 身份与数据范围 | `CallerContext(user_id, org_id, roles, site_codes, allowed_company_ids)` | IAM 下发的会话上下文；服务端按 `allowed_company_ids` 过滤 |

替换真实 CRM 时只需实现同名两个方法并保持返回字典的键不变，工具层与测试都不用改。
身份透传的口径：每个出站请求都带 `X-User-Id`、`X-Org-Id` 与 `Authorization`，
数据范围外的对象在 CRM 侧返回 `None`，工具层统一按 `status=empty` 输出，不区分「不存在」与「无权」，
避免通过结果差异探测对象存在性。

## 4. 验收标准对照

| # | 验收标准 | 落点 | 证据 |
| --- | --- | --- | --- |
| 1 | keyword 命中 3 家时只返回名称、行业与 company_id | `_by_keyword` 只投影三元组；`RESULT_SCHEMA` 的 candidates 项 `additionalProperties:false` | `tests/test_ac1_candidates.py`（5 例）、`docs/checks/ac-demo.log` AC1 段 |
| 2 | 结果不含手机号与邮箱，联系人姓名在模型请求体中为占位符 | `_detail` 丢弃 phone/email；`PiiVault` 换名；`executor.scrub` 兜底 | `tests/test_ac2_pii.py`（10 例） |
| 3 | 数据范围外返回空结果，CRM 桩收到的请求带当前用户身份 | `CrmStub._in_scope` + `_headers_for` | `tests/test_ac3_scope.py`（9 例） |
| 4 | 8 个虚构问答测试全部通过 | `tests/test_ac4_qa.py` 恰 8 个用例（Q1–Q8，一题一例） | 全绿；`docs/checks/pytest-verbose.log` |

## 5. 数据与合规

- 全部企业名称、行业、联系人、电话与邮箱均为本工单构造的虚构数据；电话用 `1380000xxxx` 段，
  邮箱用 `example-fictional.test` 域名。CRM 桩里保留 phone/email 是**为了证明工具层会把它们丢掉**，
  这两个字段不会出现在任何工具结果里。
- 工具只读：不写 CRM、不落库、不导出文件；单次最多 5 家，工具描述里明写「不能用于导出名单」。
- 配置与密钥只从环境变量读取（演示工程本身不需要任何密钥）；未引入任何向境外发送数据的第三方 SDK。
- 交付物不含客户名称。

## 6. 测试与日志

| 文件 | 内容 |
| --- | --- |
| `docs/checks/pytest-verbose.log` | `python -m pytest -v` 原始输出，55 例逐条 PASS |
| `docs/checks/clean-clone-pytest.log` | 从本仓库重新取全部文件到空目录后跑 `python -m pytest -v` 的原始输出，55 passed，退出码 0（证明不依赖开发机上的残留文件） |
| `docs/checks/ac-demo.log` | `python scripts/demo.py` 的四条 AC 实测输出（候选三元组、占位符请求体、身份头、8 个问答） |
| `docs/checks/ac-map.log` | 每个测试文件对应的验收标准编号 |

测试文件与验收标准的对应：`test_ac1_candidates.py` / `test_ac2_pii.py` / `test_ac3_scope.py` / `test_ac4_qa.py` 四条 AC 各一个文件；`test_contract.py`（15 例）是 AC 之外的契约回归——参数互斥、schema 违约、fields 投影、3000 字上限、注册表只读标志、调用前后桩数据不变；`test_api.py`（5 例）是 FastAPI 调试路由的冒烟（/healthz、/tools、调用路由、越权账号、未知账号）。两者都不是新增需求，而是防止改动时把 AC1–AC4 的机制悄悄改坏的护栏。

## 7. 已知边界

- CRM 与 IAM 均为桩：真实系统的分页、错误码、限流未实现，替换时按上表两个方法对接。
- 近 30 天动态只返回聚合计数（活动参与次数、工单数量），不含明细列表——本单需求只要计数。
- 调试路由的身份来自服务端环境变量 `MEMBER_LOOKUP_DEMO_USER`，**不接受任何请求参数或请求头指定身份**，因此请求方无法冒充他人或抬升数据范围；真实链路中该值由 IAM 会话上下文提供。`tests/test_api.py` 里有一条用例专门验证：带上冒充用的身份请求头，越权查询依然是空结果。
