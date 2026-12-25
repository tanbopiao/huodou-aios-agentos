# 变更记录 · 火斗云智AIOS AgentOS

> 锚定：Ω₀⊂⊙∞⊂Ω ｜ DID-BR-000002 ｜ ZR-NODE-DC2E51C0
> 口径：只记录**已在本仓落地且可回归验证**的变更；「闸门通过、内容待补」的轮次单列，不写成已完成。
> 版本语义：`0.1.x` 为本地骨架线（自 0.1.2 起发布 PyPI），不代表生产可用。

## 0.1.3 — 2026-12-25

### 新增（R6–R9 实质内容补齐，四轮全部 DONE）
- **R6 降级与异常路径加固**：`tests/test_degradation_paths.py`（6 项）——算子异常降级不中断流水线、缺失上游 `degrade` 事件留痕、预算超时与轮次耗尽停机原因可区分、非法 `BudgetConfig` 明确报错、降级/异常/预算停三类审计事件 action 与 result 两两可区分。
- **R7 审计回放与快照恢复加固**：`AuditLog.replay()` 按序回放（action/subject 计数、时间戳回退登记为 regression 不抛出、坏行穿透、原始文件保持只追加）；`RuntimeSnapshotStore.load()` 新增 `expected_audit_event_count` 校验，审计高度与快照不符时抛明确 `SnapshotError`（"审计高度与快照不符，拒绝恢复"），不伪造连续性。`tests/test_audit_replay.py`（3 项）。
- **R8 本地实体/别名/冲突巡检**：`tools/entity_alias_audit.py` 离线纯标准库 CLI——别名撞车（同一别名映射多个实体 id）与属性冲突（同一实体 id 属性取值不一致）检出，干净输入零冲突退出码 0，输出确定性可复算，支持 `--out` 写回执。`tests/test_entity_alias_audit.py`（4 项）。
- **R9 离线合成场景扩充**：`tests/test_offline_scenarios.py`（4 项）——真值提炼（去重+共识）、风险分级（yellow/orange/red 有序与升级）、因果旁路（缺失上游降级继续+审计留痕）、角色隔离（白名单外工具拒绝并停机）。全部使用 `[SYNTHETIC-FICTIONAL]` 虚构夹具。

### 元循环增量（A1–A9）
- `agentos/core/meta_loop.py`：A1 元感知 → A2 元学习 → A3 元吸收 → A4 元创造 → A5 元自治验证 → A6 元校验 → A7 元存储 → A8 元修复 → A9 元迭代闭环；映射到现有 Context、AuditLog、Pipeline、Registry、快照与 backlog，不新增第 28 个业务算子。
- `meta-loop` CLI 与 `tests/test_meta_loop.py`：闭环顺序、候选吸收闸门、修复动作、状态/产物哈希、审计留痕与离线导入回归。
- `agentos/core/lessons.py` 与 `tests/test_lessons.py`：A2 教训账本（追加式 JSONL、证据 SHA-256 去重、审计/上下文/元循环离线提炼、坏行登记与敏感键剥离）；不新增第 28 个业务算子。
- `agentos/core/repair_round.py` 与 `tests/test_repair_round.py`：A8 闸门红本地修复轮；失败闸门与上下文降级生成有界 `pending` 动作，动作按 issue 哈希去重并受上限约束，初始/复跑闸门结果、证据哈希与审计事件写入追加式账本；`repair-round` CLI 导出结构化 JSON；不自动改源码、不外发、不新增业务算子。
- `agentos/core/iteration.py` 与 `tests/test_iteration.py`：A9 轮次自驱认领编排器；依赖完成后才可选，`needs_authoring` 闸门轮保持待补齐，BLOCKED 轮次受重试上限约束；选择结果、依赖原因、证据哈希与 A1 闭环边界可回溯；`iterate` CLI 导出结构化 JSON；不新增定时任务或第 28 个业务算子。

### 台账
- `roadmap/round-state.json`：R6–R9 置 DONE、移除 `needs_authoring`，R1–R14 全部 DONE。
- `receipts/AIOS-ROUND-R6..R14-20261225.json`：补 `authoring` 记录，`status_after` 置 DONE。
- 测试基线：**186 passed**（元循环/教训账本/修复轮既有回归 + A9 轮次迭代 7 项与 CLI 冒烟覆盖）。

## 0.1.2+local — 2026-12-25

### 新增
- `tools/feed_s1_collect.py`：S1 本地档案养料采集层。离线（构造上无网络调用）、只追加、按 `sha256(source_type|source_ref|statement)` 去重、每轮上限 8 条、PII 脱敏；候选一律 `needs_review`，不自行升级为真值。仓外私有档案默认 `archive_deferred`，不落入 public 仓。
- `evolution/candidates.s1.jsonl` / `feed-manifest-s1.json` / `dedup.index.s1.json`：S1 层首轮采集成品（8 条，源于轮次收口与部署/架构强制约束）。
- `tests/test_feed_s1.py`：离线性、清单契约、只追加去重、上限、脱敏五条回归。
- `tools/round_runner.py` 新增 `feed-s1` 闸门：采集器存在性 + 静态网络调用扫描 + dry-run 契约校验，接入 `gate=="feed-s1"`。
- `roadmap/round-state.json` 增 `R11`（AIOS-2，S1 养料层落地，gate=`feed-s1`）。

### 说明
- R6–R9 仍为 `GATES-PASS`（`needs_authoring=true`），内容未补，不计入本版本。
- 定时链路口径不变：`STAGE_AO` 每次最多吞 1 轮；无 PENDING 时 `AO=SKIP`，不新增 cron。

## 0.1.1+local — 2026-12-25

### 修复
- **审计链完整性（R0 热修）**：并发追加曾把整行打散，2773 行日志中出现 8 行碎片，导致 `agentos run` 在 `read_all` 处直接抛 `JSONDecodeError`、CLI 不可用。写侧改为 `os.open(O_APPEND)` + `flock` 独占锁 + 单次 `os.write` + `fsync`；读侧 `read_all(tolerate=True)` 跳过坏行并登记行号，`health`/`export` 暴露 `integrity.corrupted_lines`。原始文件保持只追加不改写，坏行证据留在原位。
- **元数据一致性**：README 远端可见性表述与远端实测不一致（文中称"私有基线镜像仓"，AtomGit API 实测为 public）；改为按实测口径表述，并标注核验方式与时间。

### 新增
- `tests/test_audit_integrity.py`：坏行容错、严格模式抛错、多进程并发追加整行原子性。
- `CHANGELOG.md`（本文件）：版本与轮次变更单一事实源。
- `docs/LOCAL-DEPLOY-CHECKLIST.md` 纳入 `metadata-consistency` 闸门的必检项。

### 变更
- 版本口径 `0.1.0+local` → `0.1.1+local`（`pyproject.toml` 与 `agentos/__init__.py` 同步）。
- `tools/round_runner.py` 增加 `metadata-consistency` 闸门：CHANGELOG/版本/清单/回执四处交叉校验，防止"闸门空转即绿灯"。

## 0.1.0+local 基线（R1–R5 已收口）

| 轮次 | 内容 | 状态 | 证据 |
|---|---|---|---|
| R1 | E2E 证据绑定收口（预算轮次覆盖 27 算子、op18 产物登记、完成判定同源） | DONE | commit `223035a` → merge `c99992b` |
| R2 | 算子台账与注册表 parity（27 条 status/depends_on/blocking_reason 对齐） | DONE | commit `9ddb409` / `8b1adef` |
| R3 | 本地部署清单深化 | DONE | `docs/LOCAL-DEPLOY-CHECKLIST.md` |
| R4 | 文档一致性自检（算子数/测试数/版本/状态词） | DONE | `receipts/AIOS-ROUND-R4-20261225.json` |
| R5 | 干净环境 wheel 安装冒烟 | DONE | wheel build + venv 离线安装 + `cli health` |

### 闸门通过、内容待补（不写入上面版本行）
| 轮次 | 内容 | 状态 |
|---|---|---|
| R6 | 降级与异常路径加固 | GATES-PASS |
| R7 | 审计回放与快照恢复加固 | GATES-PASS |
| R8 | 本地实体/别名/冲突巡检续跑 | GATES-PASS |
| R9 | 离线合成场景扩充 | GATES-PASS |

## 记录规则

1. 只有 `round-state.json` 状态为 `DONE` 且回执可查的轮次，才写入版本段落。
2. `GATES-PASS` 只说明机器闸门通过，不代表功能完成；不得在对外材料中改写为已完成。
3. 每条变更须能回溯到提交号、回执文件或测试用例；无证据条目一律删除。
4. 版本号变更必须同时改 `pyproject.toml`、`agentos/__init__.py` 与本文件首段，缺一即视为元数据不一致。
