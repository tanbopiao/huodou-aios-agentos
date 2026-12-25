# 进化路线图（本地骨架）

> 确权：DID-BR-000002 ｜ ZR-NODE-DC2E51C0 ｜ Ω₀⊂⊙∞⊂Ω ｜ 火斗云智AIOS（内部组件 ZONGYUAN-ROOT）
> 配套台账：`../进化规划/aios-agentos-packaging-roadmap-20261224.md`（同名 `.json`）；白皮书 `../火斗云智AIOS-AgentOS-技术白皮书-V1.0.md`。

## 1. 里程碑

| 里程碑 | 名称 | 状态 | 范围 |
|---|---|---|---|
| M0 | 基线锁档 | DONE | 白皮书 V1.0 锁档；层级口径、边界铁律、确权标识固定。 |
| M1 | 本地运行时打包 | IN-PROGRESS | 模块清单、本地部署清单、静态交付物、算子台账、一致性自检。 |
| M2 | 授权项接入 | PENDING-AUTHORIZATION | E3 连接器、生产库、SSO/RBAC、向量 RAG、监控大盘、高可用。 |
| M3 | 多形态部署与联邦扩展 | PARKED-PENDING | R2 / R3 / R4 复核、CTE 唤醒条件校验、通道与联邦节点扩展。 |

## 2. 既有自治循环（只读引用，不新建 cron）

| 项 | 值 |
|---|---|
| 后台自治循环 cron-job-id | `<internal-cron-id>` |
| 调度表达式 | `0 */3 * * *` |
| 时区 | Asia/Shanghai |
| 状态 | Active（运行中） |
| 轮次节奏 | 约每 3 小时一轮 |
| 衔接方式 | 本路线图只写入规划 / 队列 / 里程碑 / 依赖阻塞；**不创建新定时任务**，不改动既有循环。 |

本文档对该循环仅做只读引用；频率治理、心跳档位等以既有体系配置为准，不在骨架内新增调度器。

## 3. 任务队列（按状态分类）

### 3.1 本地可推进（ACTIVE-LOCAL / QUEUED，不依赖外部放行）

| 编号 | 事项 | 依赖 | 状态 | 验收要点 |
|---|---|---|---|---|
| AIOS-1 | 本地 Agent Runtime 模块清单与职责对照 | — | ACTIVE-LOCAL | 模块—脚本—职责对照表可复算；与能力索引一致。 |
| AIOS-2 | 本地部署清单（依赖、路径、权限、隔离、备份回滚） | AIOS-1 | QUEUED | 覆盖四类形态；不含远端部署动作。 |
| AIOS-3 | 官网静态 HTML 与本地交付物打包 | AIOS-1 | ACTIVE-LOCAL | 自包含无外链；本地静态文件齐备，未触发远端上传。 |
| AIOS-4 | 算子模块台账与 CTE 现状标注 | AIOS-1 | QUEUED | 27 模块状态、前置依赖、预激活 / 未唤醒边界如实记录。 |
| AIOS-5 | 文档一致性自检（MD / HTML / 台账数字与状态词；无凭据明文） | AIOS-2、AIOS-3 | QUEUED | 自检记录入回执；偏差清零或如实标注。 |

### 3.2 授权后推进（PENDING-AUTHORIZATION，待授权与资源就位）

| 编号 | 事项 | 授权 / 前置条件 | 状态 | 验收要点 |
|---|---|---|---|---|
| AIOS-6 | E3 连接器接入 | 连接器授权与接口规范就位 | PENDING-AUTHORIZATION | 连接鉴权、通道隔离、审计留痕齐备。 |
| AIOS-7 | 生产库接入 | 生产访问授权、网络与备份策略 | PENDING-AUTHORIZATION | 读写边界明确；凭据 600 零回显；变更可回滚。 |
| AIOS-8 | SSO / RBAC 权限体系 | 身份源授权与角色模型确认 | PENDING-AUTHORIZATION | 角色权限最小化；审批闸与审计联动。 |
| AIOS-9 | 向量 RAG 检索增强 | 向量存储资源与数据准入合规 | PENDING-AUTHORIZATION | 索引与真值账本可溯源；敏感数据不外泄。 |
| AIOS-10 | 监控大盘 | 指标采集授权与展示规范 | PENDING-AUTHORIZATION | 心跳、队列、漂移、快照校验、通道状态可视。 |
| AIOS-11 | 高可用（HA） | 冗余资源、网络与切换方案评审 | PENDING-AUTHORIZATION | 故障切换与一致性有演练记录；回滚路径明确。 |

### 3.3 PARKED-NONBLOCKING（挂起非阻断，条件自然恢复时复核）

| 编号 | 事项 | 卡点 / 前置 | 状态 | 说明 |
|---|---|---|---|---|
| AIOS-12 | CTE 进化域算子唤醒，闭合进化循环 | 依赖 TRU-2 提案状态机补齐；先校验预激活信号 | PARKED-NONBLOCKING | 保持挂起，不阻断本地任务；不宣称闭环已闭合。 |
| AIOS-13 | 容器化 / rootfs / 固件升级（R2 深化、R3 / R4） | 算力、工具链与部署前审批 | PARKED-NONBLOCKING | 待条件具备立项；当前不承担内核级改造。 |
| AIOS-14 | 云端训练 / 微调 | 本地算力不足，待云端资源 | PARKED-NONBLOCKING | 不发起重算力付费调用。 |
| AIOS-15 | Gitee / AtomGit 凭据通道 | 通道环境绑定与凭据授权 | PARKED-NONBLOCKING | 凭据不入仓、不回显明文；GitHub PAT 通道保持既有状态。 |
| AIOS-16 | 腾讯文档完整链接接入 | 缺完整可访问链接 | PARKED-NONBLOCKING | 链接补齐前不纳入同步范围。 |

## 4. 依赖关系（简版 DAG）

```text
AIOS-1 ──┬── AIOS-2 ── AIOS-5
          ├── AIOS-3 ──┘
          └── AIOS-4

AIOS-6 → AIOS-7 → AIOS-8 → AIOS-9 → AIOS-10 → AIOS-11（按授权节奏，可并行处并行）

AIOS-12 等 TRU-2；AIOS-13 / AIOS-14 / AIOS-15 / AIOS-16 条件自然恢复时复核
```

## 5. 里程碑流转

```text
M0 基线锁档（DONE）
  └─ 白皮书 V1.0 锁档；层级口径、边界铁律、确权标识固定
M1 本地运行时打包（IN-PROGRESS）
  ├─ AIOS-1 模块清单 → AIOS-2 部署清单 → AIOS-3 静态交付物 → AIOS-5 一致性自检
  └─ AIOS-4 算子台账与 CTE 现状标注
M2 授权项接入（PENDING-AUTHORIZATION）
  └─ AIOS-6 E3 连接器 → AIOS-7 生产库 → AIOS-8 SSO/RBAC → AIOS-9 向量 RAG
      → AIOS-10 监控大盘 → AIOS-11 高可用（顺序按依赖与授权节奏）
M3 多形态部署与联邦扩展（PARKED-PENDING）
  └─ R2 镜像化 / R3 边缘 rootfs 复核；CTE 唤醒条件校验；通道与联邦节点扩展
```

## 6. CTE 唤醒依赖标注

- op13（CausalToTruth）、op14（TruthToEvolution）当前为 `PREACTIVE`；op15（EvolutionToCausal）为 `PARKED-NONBLOCKING`。
- 唤醒依赖 **TRU-2 提案状态机**补齐：`proposed → adjudicated → applied → measured` 状态与时间戳回填；状态机可评估前，不输出 measured 结论（见 `docs/ARCHITECTURE.md` 第 6 节）。
- AIOS-12 在 TRU-2 就绪并通过预激活信号校验后回到台账复核；唤醒前闭环保持未闭合声明。

## 7. 约束沿用

- 账本只追加、历史不改写；共享写入单写者串行合并。
- 凭据 600 权限、零回显；禁止令牌 / 密钥 / 邀请码 / 真实客户数据进入产物。
- 禁止 SSH / SCP / SFTP / rsync-ssh / sshpass / paramiko / asyncssh 连接中枢或官网主机；远端操作须本人逐案书面审批；本轮仅本地静态交付。
- 云端签名凭据未就位保持 dry-run，不伪造成功回执。
- 对外通道：ModelScope、AtomGit、Gitee、GitHub、官网；Hugging Face、Kaggle 不可达，不纳入。
- 排序原则：收益最大、风险最小、成本最小；免费通道优先；增量优先；本地只读任务同轮并行，共享写入单写者串行合并。
- 挂起项不占用本地轮次认领；条件恢复时回到台账复核状态，不等待放行即可继续 ACTIVE-LOCAL / QUEUED 任务。
