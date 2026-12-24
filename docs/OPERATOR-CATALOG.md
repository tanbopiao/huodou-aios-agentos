# 27 算子目录（本地骨架）

> 确权：DID-BR-000002 ｜ ZR-NODE-DC2E51C0 ｜ Ω₀⊂⊙∞⊂Ω ｜ 火斗云智AIOS（内部组件 ZONGYUAN-ROOT）
> 事实源：`registry_seed/operators_27.json`；`dataset/registry/operators_registry.json` 与之一致。元数据以种子台账运行时加载为准，代码只绑定实现类与算子 id。

## 1. 状态统计

| 状态 | 数量 | 口径 |
|---|---|---|
| `ACTIVE-LOCAL` | 17 | 本地可推进：不依赖外部放行，本地可实现最小可运行逻辑。 |
| `PREACTIVE` | 2 | CTE 预激活：适配器链路已预激活，进化域 measured 结论在前置状态机就绪前不输出。 |
| `PARKED-NONBLOCKING` | 8 | 挂起非阻断：外部依赖未授权或进化域未唤醒；只留适配边界与接口，不伪装生产完成。 |
| `PENDING-AUTHORIZATION` | 0 | 授权后推进：待授权与资源就位（生产库、SSO/RBAC、向量 RAG、监控大盘、高可用、E3 连接器等跨切面基础设施）。 |
| **合计** | **27** | 十层依赖拓扑；层序不可倒置 |

本地骨架当前无 `PENDING-AUTHORIZATION` 算子；该状态用于生产库、SSO/RBAC、向量 RAG、监控大盘、高可用、E3 连接器等跨切面基础设施（见 `ROADMAP.md`）。

## 2. 目录表（按十层分组）

### 第 1 层 · 真值过滤与深度蒸馏

| id | code | 名称 | 状态 | 依赖 | 默认模式 | 阻塞原因 |
|---|---|---|---|---|---|---|
| 1 | `op01_p4_truth_reconcile` | P4 真值对账 | `ACTIVE-LOCAL` | — | light | — |
| 2 | `op02_p7_external_anchor` | P7 外部锚定 | `ACTIVE-LOCAL` | 1 | light | 实时外部事实源拉取通道未授权；本地仅对提供的快照事实源做匹配。 |
| 3 | `op03_truth_distill` | 真值提炼蒸馏 | `ACTIVE-LOCAL` | 1,2 | light | — |

### 第 2 层 · 流形度量与稳态映射

| id | code | 名称 | 状态 | 依赖 | 默认模式 | 阻塞原因 |
|---|---|---|---|---|---|---|
| 4 | `op04_riemann_metric` | 黎曼流形度量 | `ACTIVE-LOCAL` | 3 | light | 学习型嵌入流形距离待向量资源授权（PENDING-AUTHORIZATION 跨切面项）。 |
| 5 | `op05_smbs_steady_map` | SM-BS 双向稳态映射 | `ACTIVE-LOCAL` | 4 | light | — |
| 6 | `op06_drift_inspect` | 漂移巡检量化 | `ACTIVE-LOCAL` | 5 | light | — |

### 第 3 层 · 知识图谱秩序化

| id | code | 名称 | 状态 | 依赖 | 默认模式 | 阻塞原因 |
|---|---|---|---|---|---|---|
| 7 | `op07_entity_relation_extract` | 实体关系抽取 | `ACTIVE-LOCAL` | 6 | light | — |
| 8 | `op08_kg_completion` | 知识图谱补全 | `PARKED-NONBLOCKING` | 7 | light | 链接预测模型训练/向量检索资源未授权；当前仅输出密度与孤立节点统计。 |
| 9 | `op09_cross_doc_entity_link` | 跨文档实体链接 | `ACTIVE-LOCAL` | 7,8 | light | — |

### 第 4 层 · 因果级推理

| id | code | 名称 | 状态 | 依赖 | 默认模式 | 阻塞原因 |
|---|---|---|---|---|---|---|
| 10 | `op10_causal_traceback` | 因果链溯源回溯 | `ACTIVE-LOCAL` | 9 | light | — |
| 11 | `op11_singularity_probability` | 奇点概率预测 | `ACTIVE-LOCAL` | 10 | light | 概率预测模型待训练资源授权；当前为规则启发式分级。 |
| 12 | `op12_causal_intervention_sim` | 因果干预模拟 | `PARKED-NONBLOCKING` | 10,11 | light | 因果仿真引擎与外部因果数据未授权；本地仅登记干预变量，反事实 / 溯因结果保持占位空值。 |

### 第 5 层 · CTE 三位一体适配器

| id | code | 名称 | 状态 | 依赖 | 默认模式 | 阻塞原因 |
|---|---|---|---|---|---|---|
| 13 | `op13_causal_to_truth` | CausalToTruth | `PREACTIVE` | 12 | light | 进化域未唤醒；本适配器为预激活，measured 闭环结论暂不输出。 |
| 14 | `op14_truth_to_evolution` | TruthToEvolution | `PREACTIVE` | 13 | light | 依赖 TRU-2 提案状态机（proposed/adjudicated/applied/measured）补齐；未就绪前不输出 measured 结论。 |
| 15 | `op15_evolution_to_causal` | EvolutionToCausal | `PARKED-NONBLOCKING` | 14 | light | 进化域未唤醒；闭环 C→T→E→C 仅预激活，未宣称闭合。 |

### 第 6 层 · 结构化归档

| id | code | 名称 | 状态 | 依赖 | 默认模式 | 阻塞原因 |
|---|---|---|---|---|---|---|
| 16 | `op16_four_layer_split` | 四层结构化拆分 | `ACTIVE-LOCAL` | 13 | light | — |
| 17 | `op17_nine_metaclass_classify` | 九大元类归类 | `ACTIVE-LOCAL` | 16 | light | — |
| 18 | `op18_merkle_dag_chain` | Merkle-DAG 主链追加校验 | `ACTIVE-LOCAL` | 17 | light | — |

### 第 7 层 · 资产对账

| id | code | 名称 | 状态 | 依赖 | 默认模式 | 阻塞原因 |
|---|---|---|---|---|---|---|
| 19 | `op19_feishu_m9_ledger_reconcile` | 飞书资源 ↔ M9 账本双向溯源对账 | `PARKED-NONBLOCKING` | 18 | light | 飞书资源连接器与 M9 账本访问授权未就位；本地仅可对离线快照执行比对算法。 |

### 第 8 层 · 安全确权

| id | code | 名称 | 状态 | 依赖 | 默认模式 | 阻塞原因 |
|---|---|---|---|---|---|---|
| 20 | `op20_efuse_fuse_trigger` | eFuse 熔断触发 | `ACTIVE-LOCAL` | 18 | light | — |
| 21 | `op21_zkp_privacy_verify` | ZKP 零知识隐私校验 | `PARKED-NONBLOCKING` | 18 | light | 完整 ZKP 证明电路与可信设置未引入；当前仅做哈希承诺一致性校验。 |

### 第 9 层 · 决策与法律护盾

| id | code | 名称 | 状态 | 依赖 | 默认模式 | 阻塞原因 |
|---|---|---|---|---|---|---|
| 22 | `op22_option_generate_eval` | 方案生成评估 | `ACTIVE-LOCAL` | 19 | light | — |
| 23 | `op23_risk_identify_classify` | 风险识别分级 | `ACTIVE-LOCAL` | 22 | light | — |
| 24 | `op24_legal_opinion_draft` | 法律意见书生成 | `PARKED-NONBLOCKING` | 23 | light | 法律检索语料与执业法务复核未就位；本骨架不自动出具法律结论。 |

### 第 10 层 · 业务实体约束

| id | code | 名称 | 状态 | 依赖 | 默认模式 | 阻塞原因 |
|---|---|---|---|---|---|---|
| 25 | `op25_lv6_multiagent_sim_constraint` | Lv6 多主体仿真约束 | `PARKED-NONBLOCKING` | 23 | light | Lv6 多主体仿真运行时与 L8-MDAG 持久化通道未授权；当前仅做锚点一致性校验。 |
| 26 | `op26_role_metarule_isolation` | 角色元规则隔离校验 | `ACTIVE-LOCAL` | 25 | light | — |
| 27 | `op27_keyframe_9x16_consistency` | 9:16 国风关键帧一致性 | `PARKED-NONBLOCKING` | 25,26 | light | 图像/视频生成管线与素材库授权未就位；当前仅比对文本描述符一致性。 |

## 3. 字段说明

| 字段 | 说明 |
|---|---|
| id | 算子编号 1–27，同时为拓扑序；依赖算子 id 必须小于当前算子 id。 |
| code | 实现类绑定的代码标识，对应 `agentos/operators/layerXX_*/` 下模块。 |
| 名称 | 中文算子名称，来自种子台账 `name_zh`。 |
| 状态 | `ACTIVE-LOCAL` / `PREACTIVE` / `PARKED-NONBLOCKING`；`PENDING-AUTHORIZATION` 用于跨切面授权项。 |
| 依赖 | `depends_on` 上游算子 id 列表；`—` 表示无上游。 |
| 默认模式 | `light`（默认轻量）或 `deep`（高消耗，骨架仅声明接口）。 |
| 阻塞原因 | 未本地闭环的具体卡点；`—` 表示本地可推进。占位适配器不代表生产可用。 |

## 4. 模式约定

- 默认模式：`light`。
- `light`：轻量模式：默认每日运行，本地最小计算。
- `deep`：深度模式：高消耗算子，保留周度运行，本地骨架仅声明接口。