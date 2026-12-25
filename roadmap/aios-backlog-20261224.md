# AgentOS 本地待办队列 · 20261224

> 锚定：Ω₀⊂⊙∞⊂Ω ｜ DID-BR-000002 ｜ ZR-NODE-DC2E51C0 ｜ 火斗云智AIOS
> 调度：并入既有 3 小时自治循环（`0 */3 * * *`，Asia/Shanghai）；**不新增第二条定时任务**，不改既有周期。
> 仓库：`<local-workspace>/agentos-standalone-repo`；AtomGit 私有仓 `zongyuangen/huodou-aios-agentos` 分支 `main`。

## 一·补 定时补齐轮次队列

计划卷宗：`roadmap/scheduled-completion-plan-20261225.md`；沿用既有 3 小时循环，不新增第二条定时任务。

| 轮次 | 阶段 | 补齐项 | 状态 | 关联待办 |
|---|---|---|---|---|
| R1 | A4 | E2E 证据绑定收口 | COMPLETED-LOCAL | E2E-SAMPLE / E2-EVIDENCE-BINDING |
| R2 | B1 | 算子台账与注册表 parity | COMPLETED-LOCAL | AIOS-4 |
| R3 | B2 | 本地部署清单深化 | COMPLETED-LOCAL | AIOS-2 |
| R4 | B3 | 文档一致性自检 | COMPLETED-LOCAL | AIOS-5 |
| R5 | B4 | 干净环境 wheel 安装冒烟 | COMPLETED-LOCAL | 打包基线增强 |
| R6 | C1 | 降级与异常路径加固 | COMPLETED-LOCAL | RUNTIME-GATES / AIOS-4 |
| R7 | C2 | 审计回放与快照恢复加固 | COMPLETED-LOCAL | PROV-1-NEXT-BATCH |
| R8 | C3 | 本地实体/别名/冲突巡检续跑 | COMPLETED-LOCAL | TRU-3-LOCAL |
| R9 | C4 | 离线合成场景扩充 | COMPLETED-LOCAL | E2E-SAMPLE |
| R10 | C5 | 交付物元数据治理 | COMPLETED-LOCAL | AIOS-3 / AIOS-5 |
| R11 | AIOS-2 | S1 本地档案养料采集层落地 | COMPLETED-LOCAL | 养料规划 S1 |
| R12 | A2 | 元学习教训账本 schema、离线提炼器与回归测试 | COMPLETED-LOCAL | LESSONS-LEDGER-A2 |
| R13 | A8 | 闸门红自动开修复轮 | COMPLETED-LOCAL | REPAIR-ROUND-A8 |
| R14 | A9 | 轮次认领改循环自驱 | COMPLETED-LOCAL | ROUND-ITERATION-A9 |

当前轮次：**R15 / DISPATCH 通用子智能体派发**；R1–R14 已于 2026-12-25 完成验收（pytest 186 项全绿、validate/health ok、27 算子 parity 一致、清单逐字段核验、文档偏差清零），后续按 R15 顺序推进。

## 一、本地可推进队列

| 优先级 | 编号 | 待办 | 状态 | 验收要点 |
|---|---|---|---|---|
| P0-LOCAL | AIOS-5 | 文档一致性自检 | COMPLETED-LOCAL | MD/HTML/台账数字与状态词对齐；凭据明文扫描；偏差清零或如实标注 |
| P0-LOCAL | E2-EVIDENCE-BINDING | 证据包绑定：测试哈希、前版快照、归档候选一一关联 | COMPLETED-LOCAL | 结论可回溯到输入快照、算子版本、产物哈希、审计事件号 |
| P1-LOCAL | AIOS-2 | 本地部署清单深化 | COMPLETED-LOCAL | 依赖、路径、权限、隔离、备份回滚；不含远端部署动作；逐字段核验与 RUNBOOK/CLI/健康结构对齐 |
| P1-LOCAL | AIOS-4 | 算子台账与 CTE 现状标注收尾 | COMPLETED-LOCAL | 27 模块状态、依赖、预激活/挂起边界与注册表 parity |
| P1-LOCAL | AIOS-17 | 外部不可信文本注入守卫（伪思考/间接注入预检） | COMPLETED-LOCAL | 六类特征命中降级 evidence_only，正常文本不误伤；纯函数只读，不新增算子编号 |
| P1-LOCAL | PROV-1-NEXT-BATCH | 下一小批已归档会话哈希与来源核验 | QUEUED | 有界小批；不补造来源或时间线 |
| P1-LOCAL | TRU-3-LOCAL | 本地实体/别名/冲突巡检续跑 | QUEUED | 维持实体 27、别名 14、冲突 0；远端回填待授权 |
| P1-LOCAL | RUNTIME-GATES | 运行时预算闸门与完成判定器 | COMPLETED-LOCAL | 轮次、超时、输出大小上限；完成由证据清单判定；本地快照恢复预算、上下文、审计高度与终止原因 |
| P1-LOCAL | E2E-SAMPLE | 离线端到端场景样例与 pytest | COMPLETED-LOCAL | 真值→决策→产物→证据归档链路纳入测试 |
| P0-LOCAL | META-LOOP-A1-A9 | A1–A9 元自治循环吸收进 AgentOS | COMPLETED-LOCAL | 九阶段顺序闭环；候选吸收闸门；修复动作有界；保持 27 算子；快照/哈希/审计留痕；CLI 导出 JSON |
| P0-LOCAL | LESSONS-LEDGER-A2 | A2 元学习教训账本与离线提炼器 | COMPLETED-LOCAL | 追加式 JSONL、证据 SHA-256 去重；审计/上下文/元循环输入提炼；坏行登记、敏感键剥离、离线导入回归 |
| P0-LOCAL | REPAIR-ROUND-A8 | A8 闸门红本地修复轮 | COMPLETED-LOCAL | 闸门失败触发修复轮；动作去重与上限；初始/复跑闸门留痕；追加式账本、审计事件、离线导入回归；动作保持 pending，不自动外发 |
| P0-LOCAL | ROUND-ITERATION-A9 | A9 轮次自驱认领 | COMPLETED-LOCAL | 依赖完成后才可选；needs_authoring 闸门轮保持待补齐；BLOCKED 重试上限；确定性选择、证据哈希、审计留痕；不新增定时任务或业务算子 |
| P2-LOCAL | REC-2/REC-3 | 竞品与风险矩阵 | QUEUED | 仅用已核验公开材料；不补造定价或风险分值 |
| P2-LOCAL | RECEIPT-VERIFY | 白皮书提炼版推送回执核验 | QUEUED | 以实际命令结果为准；未核验前不记为已发布 |

## 二、授权后推进（依赖顺序）

AIOS-6 E3 连接器 → AIOS-7 生产库 → AIOS-8 SSO/RBAC → AIOS-9 向量 RAG → AIOS-10 监控大盘 → AIOS-11 HA。

前置条件：本地闭环稳定、明确授权、凭据与资源就位；当前为占位适配器，调用抛 `StorageUnavailableError`。

## 三、挂起非阻断

- AIOS-12 CTE 进化域唤醒：等 TRU-2 状态机；不宣称 measured 闭环。
- AIOS-13 容器化 / rootfs / 固件升级：等算力、工具链与审批。
- AIOS-14 云端训练 / 微调：不发起付费重算力调用。
- AIOS-15 Gitee / AtomGit 通道：AtomGit 私有仓已推送 main；Gitee 仍待授权；凭据不入仓。
- AIOS-16 腾讯文档链接：缺完整链接，暂不纳入同步。

## 四、阻塞与待裁决

- **账本早期缺口**：38 条只追加；早期 25 条 prev 衔接缺口待中枢裁决，不自行修补。
- **A2A 429**：无 node_id/api_key；重试前重新拉目录树最新版本与 tree_hash；凭证不与中枢 MCP 混用。
- **ModelScope**：远端数据集未发布；待凭证核验与公开级别确认，默认 private。
- **官网部署**：受 SSH 审批红线约束；当前仅本地静态文件。
- **公开仓库更新**：待授权在线窗口；离线循环不执行远端写。

## 五、边界

外部写入仅限既有私有镜像元数据校正；付费 API 0；不新增定时任务；不虚构指标；凭据不进入仓库、台账、日志或消息。
