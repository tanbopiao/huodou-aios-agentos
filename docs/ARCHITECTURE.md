# AgentOS 架构说明（本地骨架）

> 确权：DID-BR-000002 ｜ ZR-NODE-DC2E51C0 ｜ Ω₀⊂⊙∞⊂Ω ｜ 火斗云智AIOS（内部组件 ZONGYUAN-ROOT）
> 适用范围：本仓库 `agentos/` 本地骨架；白皮书外部脚本（调度器、记忆引擎、网关同步等）不在本仓库内，本文仅做职责对照引用。

## 1. 分层总览

AgentOS 采用**底座内核层 + 用户态控制平面**两段式结构。控制平面运行在普通用户进程中，经系统调用与标准运行时接口使用 Linux 能力；不直接操作内核内部数据结构。

### 1.1 Linux 内核层 与 Agent Runtime 控制平面对照

| 维度 | Linux 内核层（底座） | Agent Runtime 控制平面（用户态进程集合） |
|---|---|---|
| 任务调度 | CPU 调度、进程 / 线程时间片分配、中断与上下文切换 | 任务编排：算子按十层拓扑顺序执行；PARKED / PREACTIVE 算子不阻断流水线；缺失上游产物时标记降级并继续。 |
| 内存管理 | 虚拟地址空间、页表、缺页处理、内存回收 | 上下文（`Context`）在进程内存中暂存各算子输出、产物与降级记录；状态外置到本地 JSON / 审计日志，进程可重启后从持久层恢复。 |
| I/O 与设备 | 文件系统、块设备、网络协议栈、驱动模型 | 本地文件读写（`LocalJsonStore`、`AuditLog`）；外部数据库、向量库、远端账本、网络通道均为占位适配器，默认不建立真实连接。 |
| 进程资源隔离 | namespace、cgroup、用户 / 权限边界、进程文件描述符隔离 | 进程内模块职责隔离；角色 / 人设规则域隔离（`role_isolation`）；凭据域与配置、日志、台账域分离；容器 / VM 形态下的隔离手段见 `docs/DEPLOYMENT.md`。 |
| 账本与状态 | 内核不持有业务真值账本 | 真值台账由注册表种子与本地 JSON 存储承载；审计链只追加；快照哈希校验支持回滚基线。 |
| 记忆 | 内核缓存 / 页面缓存不属于业务记忆 | 记忆节点能力在骨架内由上下文快照与本地持久层对应；独立记忆索引、三角记忆同步引擎属白皮书外部模块，本仓库未挂载。 |
| 工具网关 | 内核提供系统调用与网络栈 | MCP / A2A 网关占位（`connectors`）：只定义工具白名单、参数与权限校验、审计留痕的接口契约；外部通道授权就位后再填充实现。 |
| 审批闸 | 内核不做业务审批 | 高危操作强制人工审批、裁决仲裁、状态机准入属控制平面职责；骨架内预留状态与审计落点，完整审批引擎属后续授权项。 |
| 质检与防漂移 | 内核不做业务质量门禁 | 漂移巡检算子（op06）与漂移闸门（`drift_gate`）量化概念漂移；角色隔离与关键帧一致性约束防止规则串扰。 |
| 快照与回滚 | 内核镜像 / 转储不属于业务基线 | 变更前置快照、哈希校验、失败回滚、基线只读锁档；骨架提供 Merkle-DAG 链与本地存储，快照治理完整脚本属外部模块。 |
| 联邦节点通信 | 内核提供网络报文与套接字 | 跨节点记忆池、语义对齐、多平台通道同步属控制平面；骨架 `A2AAgentAdapter` 仅为未授权占位。 |

### 1.2 边界铁律（必须保持）

1. **规则归属**：元法则、元规则、27 算子逻辑、CTE 适配器、角色约束等自治规则全部位于用户态应用栈；其升级、追加、演化通过种子真值注入与用户态服务版本迭代完成。
2. **不侵入底座**：本骨架**不为承载业务规则而修改内核源码、编译内核模块或重打内核固件**；不改动内核 `.config`。控制平面与 Linux 底座解耦，同一自治栈可在裸机、容器、虚拟机、轻量边缘节点上迁移运行。
3. **调用方向**：用户态 → 内核（系统调用 / 标准运行时接口）单向使用；用户态不直接访问内核内部结构。
4. **可替换性**：控制平面不绑定特定内核补丁；底座裁剪与内核级改造属于独立立项（R3 / R4 路线，见 `docs/DEPLOYMENT.md`）。

## 2. core 模块职责

代码位置：`agentos/core/`。各模块公开类型的签名见 `docs/API-REFERENCE.md`。

| 模块 | 职责 | 主要类型 |
|---|---|---|
| `base.py` | 算子抽象基类、元数据载体、结果与产物模型；定义算子运行契约（输入 `Context`，输出 `OperatorResult`）。 | `Artifact`、`OperatorResult`、`OperatorMetadata`、`Operator`（抽象基类） |
| `registry.py` | 从种子 JSON 运行时加载算子元数据；注册算子实现类与 id 的绑定；执行数量、id 连续性、上游依赖、层级一致、无环、状态与模式合法、schema 存在等拓扑校验；导出拓扑顺序与外部适配器占位契约。 | `Registry`、`RegistryError`、`get_registry` |
| `pipeline.py` | 十层流水线编排：按 layer 升序、层内按 id 升序执行；上游产物写入上下文供下游读取；PARKED / PREACTIVE 不阻断；缺失上游产物时降级记录并写审计；`plan()` 导出与执行一致的调度计划；非法模式或网络访问配置拒绝构造。 | `Pipeline`、`PipelineConfigError` |
| `meta_loop.py` | A1–A9 元自治循环编排：感知、学习、吸收、创造、自治验证、校验、存储、修复、迭代；映射到现有运行时模块与算子，不新增第 28 个业务算子。 | `MetaLoop`、`MetaStage`、`MetaStageResult`、`MetaLoopResult` |
| `lessons.py` | A2 元学习教训账本：本地追加式 JSONL、证据 SHA-256 去重、审计回放/上下文降级/元循环学习结论离线提炼；敏感键写入前剥离，不触网。 | `LessonsLedger`、`LessonRecord`、`SCHEMA` |
| `repair_round.py` | A8 元修复：闸门红触发本地修复轮，定位失败闸门与上下文降级，生成有界 `pending` 修复动作，记录初始闸门与复跑闸门结果；不自动改源码、不外发。 | `RepairRound`、`RepairAction`、`RepairRoundResult`、`SCHEMA` |
| `iteration.py` | A9 元迭代：按依赖完成状态、作者补齐标记与 BLOCKED 重试上限确定性选择下一轮；输出跳过原因、依赖结果、证据哈希与闭环指回 A1 的边界记录。 | `RoundIteration`、`RoundSelection`、`IterationResult`、`SCHEMA` |
| `context.py` | 运行上下文：算子输出存取、产物登记、结果列表、降级记录与可序列化快照；支持按 id 取结果与降级算子清单。 | `Context` |
| `config.py` | 运行配置加载与凭据隔离判定；加载前扫描敏感键，配置域不得写入凭据原文；提供配置是否与凭据分离的布尔判定与离线口径断言。 | `load_config`、`config_isolated_from_credentials`、`assert_offline_config`、`ConfigError` |
| `storage.py` | 本地 JSON / JSONL 文件存储；外部数据库、向量检索、远端账本适配器为占位实现，被调用时抛 `StorageUnavailableError`（非静默降级）；各适配器提供 `contract()` 占位契约。 | `LocalJsonStore`、`LocalJsonlStore`、`ExternalDatabaseAdapter`、`VectorStoreAdapter`、`RemoteLedgerAdapter`、`StorageUnavailableError` |
| `audit.py` | 只追加审计事件 JSONL；事件字段为主体 / 时间 / 对象 / 动作 / 结果 / 依据；写入前剥离敏感字段，凭据原文零回显；支持最近事件与全量导出。 | `AuditLog` |
| `connectors/__init__.py` | MCP / A2A 网关适配层占位接口；不持有凭据明文、不建立真实网络连接；未授权调用抛 `ConnectorUnavailableError`。 | `ConnectorUnavailableError`、`MCPGatewayAdapter`、`A2AAgentAdapter` |
| `health.py` | 汇总品牌锚点、注册表校验结果、各算子状态、PARKED / PREACTIVE 清单、审计链高度与上下文快照，导出健康 JSON。 | `export_health` |

## 3. 十层流水线数据流

### 3.1 层序（来自种子台账 `registry_seed/operators_27.json`）

| 层 | 名称 | 算子 |
|---|---|---|
| 1 | 真值过滤与深度蒸馏 | op01、op02、op03 |
| 2 | 流形度量与稳态映射 | op04、op05、op06 |
| 3 | 知识图谱秩序化 | op07、op08、op09 |
| 4 | 因果级推理 | op10、op11、op12 |
| 5 | CTE 三位一体适配器 | op13、op14、op15 |
| 6 | 结构化归档 | op16、op17、op18 |
| 7 | 资产对账 | op19 |
| 8 | 安全确权 | op20、op21 |
| 9 | 决策与法律护盾 | op22、op23、op24 |
| 10 | 业务实体约束 | op25、op26、op27 |

### 3.2 数据流约定

1. **拓扑顺序不可倒置**：上游输出为下游输入；依赖算子 id 小于当前算子 id；依赖层级不得高于当前层（同层依赖允许）。校验规则由 `Registry.validate()` 执行。
2. **产物传递**：算子运行后将结果写入 `Context`；下游经上下文按键读取本层上游产物；上下文快照可序列化为 JSON 供健康检查与示例回执使用。
3. **降级而非中断**：某算子所需上游产物缺失时，上下文记录降级项（operator_id → 缺失键列表），流水线继续；审计日志记录对应事件。
4. **模式约定**：默认 `light`（轻量模式，本地最小计算）；`deep`（深度模式）为高消耗算子保留周度运行，骨架仅声明接口。
5. **分层产出**：算子产出覆盖算子状态、真值纯度、漂移率、图谱指标、奇点预警、DAG 完整性、风险矩阵、冲突标记、确权状态与异常告警；具体字段以各算子 `output_schema` 为准。

### 3.3 A1–A9 元自治循环

`core/meta_loop.py` 是流水线之上的本地控制平面循环，负责把每轮运行后的观测、候选养料、提案、验收、存储、修复和下一轮任务串成闭环。它只编排现有 `Context`、`AuditLog`、`Pipeline`、`Registry`、快照与 backlog 能力；27 个业务算子台账仍由种子 JSON 唯一维护，元循环阶段不计入算子编号。

| 阶段 | 名称 | AgentOS 落点 | 输出要点 |
|---|---|---|---|
| A1 | 元感知 | `Context` 快照、`AuditLog` 高度、`RuntimeBudget`、`Registry` 拓扑计划、养料候选 | 观测基线与观测哈希 |
| A2 | 元学习 | 降级记录、候选状态、审计证据、真值/漂移/关系/因果算子经验；`LessonsLedger` 固化可回溯教训 | 带证据哈希与来源引用的学习结论 |
| A3 | 元吸收 | 养料候选准入闸门；仅 `queued / approved / absorbed` 进入吸收队列 | 吸收清单、待审/拒绝/挂起清单 |
| A4 | 元创造 | 上下文产物、决策与风险算子经验 | 本地提案草案与可复算产物哈希 |
| A5 | 元自治验证 | `CompletionJudge` 口径、离线边界、预算、测试与配置证据 | 验收缺项清单与通过/阻塞状态 |
| A6 | 元校验 | `Registry.validate()`、审计完整性、候选来源/哈希、敏感键扫描 | 拓扑、证据与凭据策略校验结果 |
| A7 | 元存储 | `RuntimeSnapshotStore`、本地 JSON/JSONL、审计链、Merkle-DAG 清单 | 本地快照或可序列化状态字典、状态哈希 |
| A8 | 元修复 | `RepairRound` 闸门红修复轮、降级路径、eFuse 隔离思路、快照恢复、阻塞队列 | 有界 `pending` 修复动作、初始/复跑闸门记录与证据哈希 |
| A9 | 元迭代 | `RoundIteration` 依赖完成状态、作者补齐标记、BLOCKED 重试上限、快照状态、backlog | 下一轮开放任务；闭环指回 A1，不新增第二条调度任务 |

边界：元循环只做本地状态编排与证据留存；外部数据库、RAG、RBAC、HA、生产监控和远端账本仍按第 5 节占位，不通过元循环绕过授权边界。

## 4. 安全模块

代码位置：`agentos/security/`。

| 模块 | 职责 | 主要类型 / 函数 |
|---|---|---|
| `merkle_dag.py` | 多父 Merkle-DAG：块哈希并入全部父块哈希；支持线性追加与 `append_dag` 多父追加；校验父块存在性、哈希匹配与重复 id；链高、链根、导出与完整性校验；防篡改与增删改识别。 | `block_hash`、`ChainBlock`、`ChainVerification`、`MerkleChain` |
| `efuse.py` | eFuse 熔断：按违规计数评估分支状态；隔离分支禁止写主链；主链完整性保持；导出熔断状态。 | `FusedBranch`、`EfuseController` |
| `zkp.py` | 零知识承诺校验：公开输入承诺哈希、承诺一致性校验；完整证明电路与可信设置未引入，证明生成 / 校验接口为占位边界。 | `ZKPNotImplementedError`、`commitment`、`CommitmentCheck`、`verify_commitments`、`prove`、`verify_proof` |
| `role_isolation.py` | 角色 / 元规则隔离：解析 `域:规则` 规则串，检测跨域规则泄漏，输出隔离报告。 | `Leak`、`IsolationReport`、`parse_rule`、`check_isolation` |
| `drift_gate.py` | 漂移分级闸门：按漂移率（%）输出裁决结论；阈值黄 5、橙 10、红 20（与 `config/security.json`、种子 op06 一致）。 | `DriftVerdict`、`classify`、`gate` |
| `credentials.py` | 凭据策略：凭据引用仅保存指纹与末四位、600 权限标签；递归断言输出对象不含敏感键或疑似凭据原文；权限动作辅助判定。 | `CredentialPolicyError`、`CredentialRef`、`register`、`assert_no_secret`、`check_permission` |

### 4.1 安全机制与算子落点对照

| 机制 | 作用 | 骨架落点 |
|---|---|---|
| eFuse 熔断 | 基线元宪法 / 元公理永久只读；异常分支熔断隔离，保护主链不被污染 | op20 与 `efuse.py` |
| Merkle-DAG 完整性 | 逐块哈希比对，防篡改与增删改识别 | op18 与 `merkle_dag.py`；对账算子 op19 复用哈希比对思路 |
| ZKP 零知识校验 | 不暴露敏感数据本体前提下验证完整性与权属 | op21 与 `zkp.py`（电路未引入，见占位边界） |
| 角色元规则隔离 | 不同角色 / 人设规则域隔离，防止规则串扰与崩坏 | op26 与 `role_isolation.py` |
| 防漂移质检 | 概念漂移分级巡检；形象与风格一致性约束 | op06、`drift_gate.py`、op27 |

## 5. 外部能力占位边界

以下能力在骨架内**只提供接口契约与未授权异常**，不构成生产实现；对应状态口径与阻塞原因见 `docs/OPERATOR-CATALOG.md` 与 `docs/ROADMAP.md`。

| 外部能力 | 骨架落点 | 边界说明 |
|---|---|---|
| 外部数据库 | `ExternalDatabaseAdapter` | 查询方法未实现；调用抛 `StorageUnavailableError`。生产库接入属 `PENDING-AUTHORIZATION`（AIOS-7）。 |
| 向量库 / 向量 RAG | `VectorStoreAdapter` | 写入 / 检索方法未实现；调用抛 `StorageUnavailableError`。向量资源与数据准入合规就位后再填充（AIOS-9）。 |
| 远端账本 | `RemoteLedgerAdapter` | 对账方法未实现；调用抛 `StorageUnavailableError`。远端账本访问授权就位前不做远程比对。 |
| MCP 工具网关 | `MCPGatewayAdapter` | 工具列表与工具调用未接入；调用抛 `ConnectorUnavailableError`。 |
| A2A 主体通信 | `A2AAgentAdapter` | 消息发送未授权；调用抛 `ConnectorUnavailableError`。 |

## 6. CTE 预激活与进化域未唤醒边界

- **现状口径（声明与实测分离）**：第五层 CTE 三适配器 op13（CausalToTruth）、op14（TruthToEvolution）、op15（EvolutionToCausal）中，op13、op14 为 `PREACTIVE`，op15 为 `PARKED-NONBLOCKING`；进化域算子尚未完整唤醒，**闭环不宣称已闭合**。
- **前置依赖**：进化域唤醒依赖提案状态机补齐（既有任务 TRU-2：`proposed / adjudicated / applied / measured` 状态与时间戳回填）；状态机可评估前，适应度指标不输出 measured 结论。
- **流水线行为**：预激活 / 挂起算子将占位契约写入上下文，不阻断其余本地算子执行；其阻塞原因在注册表元数据与健康 JSON 中显式输出。
- **纪律**：文档、台账与回执不得把预激活表述为已上线闭环；条件满足并经校验后再复核唤醒（路线项 AIOS-12）。

## 7. 配置与运行口径

- 运行配置：`config/agentos.json`（品牌引用、运行模式、层范围、离线开关、流水线降级开关、审计格式）。
- 安全配置：`config/security.json`（漂移阈值、eFuse 阈值与主链写保护、凭据策略、角色隔离分隔符）。
- 配置文件不含凭据明文；凭据独立凭证域管理，口径见第 4 节与 `docs/API-REFERENCE.md`。
- 网络默认关闭：`runtime.offline=true`、`runtime.network_access=false`；骨架不主动发起外部连接。
- 成熟度口径：版本 `0.1.0-local`，`maturity=local-skeleton`、`production_ready=false`；本骨架为本地可测试闭环，不表述为生产完整版。
