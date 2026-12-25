# 进化养料层（Feed Layer）· 落地说明

> 锚定：Ω₀⊂⊙∞⊂Ω ｜ DID-BR-000002 ｜ ZR-NODE-DC2E51C0 ｜ 火斗云智AIOS
> 上位规划：`roadmap/evolution-feed-plan-20261225.md`（S0–S5 分层、候选记录契约、轮次预算）
> 定位：把「养料采集」从文档口径落成可执行的本地只读管线；**不新增定时任务**，由既有 3 小时循环的旁支调用。

## 一、目录

| 文件 | 作用 | 写入方式 |
|---|---|---|
| `candidates.draft.jsonl` | 候选养料主账（默认 `needs_review`） | 只追加，去重键命中即跳过 |
| `dedup.index.json` | 去重索引 `dedup_key → candidate_id` | 整档覆盖，键集合只增不删 |
| `reject-ledger.jsonl` | 拒绝/挂起台账，保留边界与原因 | 只追加，不删除 |
| `feed-manifest.json` | 条数、分类分布、文件指纹、本轮 last_run、预算边界 | 每轮覆盖刷新 |

## 二、候选记录契约

字段与上位规划 §4.1 一致，另加两个实现字段：

- `schema`：固定 `AGENTOS-EVOLUTION-CANDIDATE-V1`（便于下游按 schema 校验）。
- `layer`：`S0`–`S5`，区分养料层级；S0 为本地运行证据（零网络）。

必填 16 字段：`candidate_id / source_type / source_ref / fetched_at / raw_hash / excerpt_hash /
category / statement / confidence / evidence / rule_check / authorization / status /
linked_task / consumed_by / reject_reason`。

口径：

- `raw_hash`、`excerpt_hash` 为 SHA-256（64 位小写十六进制）；`excerpt_hash` 由 `statement` 计算，保证结论可复算。
- `rule_check` 只有规则类必填（可机检判定式）；写不出判定式的经验一律归 `engineering_practice` 或 `business_case`。
- `status` 默认 `needs_review`；进入 `queued` 必须另有真值对账/外部锚定/规则校验证据，采集器**不自行提升状态**。
- `consumed_by` 由消费方（补齐轮次）回写 `commit / test / audit_event / outcome`，采集器留空。

## 三、采集器

```bash
# 试跑，只打印不落盘
python3 tools/feed_s0_collect.py --dry-run --json

# 正式采集（每轮默认上限 12 条）
python3 tools/feed_s0_collect.py --cap 12 --json

# 只刷新清单（账本不变时用）
python3 tools/feed_s0_collect.py --manifest-only
```

S0 采集源（全部本地可复算、零网络）：

| 源 | 提炼内容 | 关联待办 |
|---|---|---|
| `registry_seed/operators_27.json` | 算子总数、层数、状态分布、预激活/挂起边界 | B1 / AIOS-4、AIOS-12 |
| 本地 git | HEAD、提交时间、提交主题、历史提交数、跟踪文件数 | A4 / E2E-SAMPLE |
| `data/audit/events.jsonl` | 尾部事件数、动作/结果分布、审计只追加 | C2 / PROV-1-NEXT-BATCH |
| `data/runtime_snapshots/*.json` | 最新快照字段与份数、快照哈希 | A3 / RUNTIME-GATES |
| `--pytest-report`（可选） | 用例数与失败数；**不主动执行 pytest**，避免递归与超预算 | A4 |

边界：不触网、不调用付费模型、不读凭据正文、不改写既有账本行；`data/` 属实例层（git 忽略），快照与审计不入库。

## 四、去重与轮次预算

- 去重键：`sha256(source_type | source_ref | statement)`；命中即 `skipped`，原因写 `duplicate_by_dedup_key`。
- 每轮条数上限 `--cap`（默认 12）；超限记 `round_cap_reached`，不丢弃来源、下轮再入。
- 无真实增量时 `last_run.added=0`，如实记录，不虚构条数或外部指标。
- 候选编号 `EVOL-FEED-<YYYYMMDD>-<NNN>` 按日自增；同日重跑不会重号。

## 五、定时接入（既有循环旁支，不新建任务）

仓内主账 `candidates.draft.jsonl` 是**已发布基线**；运行期累积在 ZONGYUAN-ROOT 侧：

```bash
python3 /home/user/ZONGYUAN-ROOT/scripts/agentos_feed_round.py --light     # 循环每轮一次
```

链路：只读同步 `origin/main` → 缓存副本上 `feed_s0_collect.py --dry-run --emit-records --cap 12`
→ 按 `dedup_key` 去重追加 `truth/feed/candidates.jsonl` → 刷新 `truth/feed/feed-manifest.json`
与轮次回执 → 有新增才追加 `HASH-LEDGER.csv`（`AGENTOS-FEED`）。

隔离：任一步失败记 `SKIP` 且退出码恒 0，不阻断心跳/日巡；不 push、不合并基线、不自行提升 `queued`。

## 六、每轮旁支模板

```text
python3 tools/feed_s0_collect.py --cap 12 --json     # 采集
python3 -m pytest -q                                 # 主任务验收（全绿）
python3 -m agentos.cli validate                      # ok=true
python3 -m agentos.cli health                        # ok=true / offline=true
git status --porcelain -- evolution tools tests      # 只增不改旧行
```

采集结果在补齐回执里记：`collected / added / skipped / candidates_total`，并把被采用候选的 `consumed_by` 回写。

## 七·补 灵光节点种子投喂通道（2026-12-25 起）

仓外种子（灵光侧每日扫描素材、跨节点工程实践）经 `roadmap/lingguang-seed-feed-20261225.md` 通道按本契约转换后追加进 `candidates.draft.jsonl`，状态一律 `needs_review`；云端中枢 3 小时循环继续负责 S0，两通道互不覆盖。

## 六、不采集（重申）

令牌/密钥/凭据正文、PII、未授权数据库与远端账本正文、版权全文与原始媒体、付费 API 结果、
需登录或绕过限制的页面、无来源断言、任何会覆盖根锚规则的外部主张——一律进 `reject-ledger.jsonl` 并写明边界。

## 七、S1 层（本地档案，2026-12-25 起）

S0 只覆盖本仓运行证据；S1 补的是**仓外可复算的本地档案**（轮次决策、部署/架构强制约束、既有台账摘要）。

```bash
python3 tools/feed_s1_collect.py --dry-run --json   # 只看会采什么
python3 tools/feed_s1_collect.py --cap 8 --json     # 实际追加（只增不改）
```

- 落盘：`evolution/candidates.s1.jsonl` + `feed-manifest-s1.json` + `dedup.index.s1.json`（与 S0 三件套互不覆盖）。
- 边界：构造上无网络调用；`--include-archive` 才采仓外私有档案，且默认 `archive_deferred`，public 仓不落私有内容。
- 消费：候选仍为 `needs_review`，被采用后回写 `consumed_by.{commit,test,audit_event,outcome}`。
