# AIOS · 进化养料层落地回执 · 20261225

> 锚定：Ω₀⊂⊙∞⊂Ω ｜ DID-BR-000002 ｜ ZR-NODE-DC2E51C0 ｜ 火斗云智AIOS
> 仓库：`zongyuangen/huodou-aios-agentos`（分支 `main`）
> 结论：养料规划从文档口径落为**可执行的离线只读管线**；本轮零网络、零付费、零新增定时任务。

## 一、交付项

| # | 交付 | 证据 |
|---|---|---|
| 1 | `evolution/` 四件套：候选主账、去重索引、拒绝台账、养料清单 | `evolution/{candidates.draft.jsonl,dedup.index.json,reject-ledger.jsonl,feed-manifest.json}` |
| 2 | S0 采集器：读算子台账 / git / 审计 JSONL / 运行时快照 / 可选 pytest 报告 | `tools/feed_s0_collect.py`（`--dry-run --cap 12 --manifest-only --json`） |
| 3 | 清单刷新器（替代失效的历史构建路径） | `tools/refresh_manifest.py`（`--check --with-tests`） |
| 4 | 契约测试 13 项：字段、去重幂等、轮次上限、清单一致、离线与无凭据/PII | `tests/test_feed_layer.py` |
| 5 | 规划回写与入口补全 | `roadmap/evolution-feed-plan-20261225.md` §七、`README.md`、`evolution/README.md` |

## 二、验收

- `python3 -m pytest -q`：**123 项全绿**（新增 13 项）。
- `python3 -m agentos.cli validate`：`ok=true`，0 errors / 0 warnings，27 算子 / 10 层。
- `python3 -m agentos.cli health`：`ok=true`，`offline=true`、`network_access=false`、`production_ready=false`。
- 养料首轮：`collected=4 / added=4 / skipped=0`，候选全部 `needs_review`、`confidence=high`、`layer=S0`；拒绝台账 4 条均写明边界。
- 采集口径：去重键 `sha256(source_type|source_ref|statement)`；每轮上限 12；同日重跑不重号、重复命中记 `duplicate_by_dedup_key`。

## 三、边界与红线

- 不触网、不调用付费模型、不读凭据正文；`data/`（审计与快照实例层）不入库。
- 候选默认 `needs_review`，采集器不自行提升 `queued`；`consumed_by` 由消费轮次回写。
- 不新增定时任务；采集作为既有 3 小时循环旁支执行。
- 未合并任何 `converge`、未改写历史账本；本仓 `main` 仅做正向增量提交。

## 四、遗留与下一轮

1. **R1 / A4 E2E 证据绑定收口**（定时补齐队列当前轮次）：把离线样例关联产物哈希、来源算子、审计事件数、预算状态，并把测试数/README/台账口径同步。
2. `--pytest-report` 通道已留但未接：后续由循环在跑完 pytest 后落报告文件再采，避免采集器内部递归跑测试。
3. S1/S2 层仍未接：S1 需共享大脑候选与本地档案摘要（授权后），S2 公开参考保持低频定向、本轮未触网。
4. `manifest.json` 的 `repo_head` 为生成时 HEAD；每次提交后由 `refresh_manifest.py` 重新锚定。
