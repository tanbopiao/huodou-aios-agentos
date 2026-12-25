# 变更记录 · 火斗云智AIOS AgentOS

> 锚定：Ω₀⊂⊙∞⊂Ω ｜ DID-BR-000002 ｜ ZR-NODE-DC2E51C0
> 口径：只记录**已在本仓落地且可回归验证**的变更；「闸门通过、内容待补」的轮次单列，不写成已完成。
> 版本语义：`0.1.x+local` 为本地骨架线；`+local` 表示离线自托管构建，不代表生产可用。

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
