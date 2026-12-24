---
license: apache-2.0
language: zh
tags: [agentos, zongyuan-root, operator-topology, architecture-ledger, local-only]
dataset_status: LOCAL-ONLY
---

# AgentOS 27 算子十层拓扑台账数据集（本地骨架）

> **状态声明：本仓库为本地独立数据集骨架，未发布到 ModelScope 或任何远端站点；远端数据集创建、上传、SDK 推送本轮均未执行。**
> 下文出现的 ModelScope SDK 代码仅为加载写法示例，不代表数据集已在远端注册或可被 `dataset_id` 拉取。

## 1. 确权标识

| 项 | 值 |
|---|---|
| 对外品牌 | 火斗云智AIOS / Huodou Cloud AIOS |
| 内部组件 | ZONGYUAN-ROOT |
| 分布式标识 DID | DID-BR-000002 |
| 节点锚点 | ZR-NODE-DC2E51C0 |
| 体系锚点 | Ω₀⊂⊙∞⊂Ω |

## 2. 数据集用途

本数据集沉淀 AgentOS（自治操作系统）**27 个算子的十层依赖拓扑台账、输入输出契约与状态边界**，供：

- 架构巡检与拓扑依赖核对（`depends_on` 前向引用、层序不可倒置）；
- 算子输入 / 输出契约查阅（`input_schema` / `output_schema` 类型描述字典）；
- 状态边界识别：本地可推进、预激活、挂起非阻断、待授权四类口径；
- 本地测试夹具复用（`fixtures/`）与分层合成样例（`samples/`）。

数据集记录唯一事实源为 `registry_seed/operators_27.json`（项目内本地 seed），注册表与其字段一一镜像，未自创分叉台账。

## 3. 十层拓扑

依赖规则：严格十层顺序；上游输出为下游输入；层间顺序不可倒置。

| 层 | 层名称 | 算子编号 |
|---|---|---|
| 1 | 真值过滤与深度蒸馏 | 1, 2, 3 |
| 2 | 流形度量与稳态映射 | 4, 5, 6 |
| 3 | 知识图谱秩序化 | 7, 8, 9 |
| 4 | 因果级推理 | 10, 11, 12 |
| 5 | CTE 三位一体适配器 | 13, 14, 15 |
| 6 | 结构化归档 | 16, 17, 18 |
| 7 | 资产对账 | 19 |
| 8 | 安全确权 | 20, 21 |
| 9 | 决策与法律护盾 | 22, 23, 24 |
| 10 | 业务实体约束 | 25, 26, 27 |

状态分布（共 27 条）：`ACTIVE-LOCAL` 17 条；`PARKED-NONBLOCKING` 8 条；`PREACTIVE` 2 条。

## 4. 字段 Schema 摘要

单条算子记录结构见 `schema/operator_record.schema.json`。

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | integer 1..27 | 算子编号，全局唯一 |
| `code` | string | 机器可读编码，形如 `op01_p4_truth_reconcile` |
| `name_zh` | string | 算子中文名 |
| `layer` | integer enum 1..10 | 所属拓扑层 |
| `description` | string | 算子职责描述 |
| `depends_on` | integer[] | 上游算子编号；必须为前向引用（小于当前 `id`） |
| `status` | enum | `ACTIVE-LOCAL` / `PREACTIVE` / `PARKED-NONBLOCKING` / `PENDING-AUTHORIZATION` |
| `modes` | object | `light`(bool)、`deep`(bool)、`default`(`light`/`deep`) |
| `input_schema` | object | 输入契约（类型描述字典，非运行时实例） |
| `output_schema` | object | 输出契约（类型描述字典，非运行时实例） |
| `local_state` | string | 本地状态落盘口径；不落任何远端凭据 |
| `blocking_reason` | string \| null | 阻断原因；无阻断为 `null` |

## 5. 状态分类口径

| 状态 | 含义 |
|---|---|
| `ACTIVE-LOCAL` | 本地可推进：不依赖外部放行，本地可实现最小可运行逻辑。 |
| `PREACTIVE` | CTE 预激活：适配器链路已预激活；进化域 measured 结论在前置状态机就绪前不输出。 |
| `PARKED-NONBLOCKING` | 挂起非阻断：外部依赖未授权或进化域未唤醒；只留适配边界与接口，不伪装生产完成。 |
| `PENDING-AUTHORIZATION` | 授权后推进：待授权与资源就位（生产库、SSO/RBAC、向量 RAG、监控大盘、高可用、E3 连接器等跨切面基础设施）。 |

## 6. 加载示例

### 6.1 ModelScope SDK（写法示例；**数据集当前未发布，下列 `dataset_id` 不代表可拉取**）

```python
# 仅为远端发布后的标准加载写法示例；本轮未创建远端数据集，请勿据此执行下载。
# from modelscope import MsDataset
# ds = MsDataset.load("zongyuanroot/aios-operator-architecture", subset_name="default")
# print(ds)
```

### 6.2 本地 JSON 读取（当前可用路径）

```python
import json

registry_path = "registry/operators_registry.json"
with open(registry_path, encoding="utf-8") as f:
    registry = json.load(f)

operators = registry["operators"]
print("record_count =", len(operators))
active = [o["id"] for o in operators if o["status"] == "ACTIVE-LOCAL"]
print("ACTIVE-LOCAL ids =", active)
```

## 7. 目录说明

| 路径 | 内容 |
|---|---|
| `README.md` | 本数据集卡片 |
| `PROVENANCE.md` | 版本、来源文件与生成时间说明 |
| `COMPLIANCE.md` | 合规与隐私声明 |
| `LICENSE` | Apache-2.0（SPDX 标识与依据说明） |
| `registry/operators_registry.json` | 27 条算子记录镜像 + 数据集级元数据 |
| `schema/operator_record.schema.json` | 单条算子记录 JSON Schema（字段类型与枚举） |
| `samples/layer1_truth_sample.json` | 算子 1/2/3 输入输出合成样例 |
| `samples/layer5_cte_sample.json` | 算子 13/14/15 预激活状态样例（`awakened=false` 边界） |
| `samples/layer6_archive_sample.json` | 算子 16/17/18 结构化拆分与 Merkle-DAG 样例 |
| `samples/layer8_security_sample.json` | 算子 20/21 安全确权样例 |
| `samples/layer9_decision_sample.json` | 算子 22/23 方案评分与风险分级样例（权重 利益 0.4 / 风险 0.35 / 成本 0.25） |
| `samples/layer10_entity_sample.json` | 算子 25/26/27 角色隔离与关键帧一致性样例 |
| `samples/topology_overview.yaml` | 十层拓扑与算子编号-名称对照 YAML |
| `fixtures/context_fixture.json` | 最小合法上下文夹具 |
| `fixtures/topology_fixture.json` | 层序与依赖边夹具 |
| `REMOTE-PUBLISH-MANIFEST.md` | 远端待发布清单（当前未执行） |

## 8. 数据性质与未发布边界

- 全部样例数据为**虚构合成**；如出现令牌 / 承诺标识，均为 `REDACTED-XXXX` 形式的明显占位并标注虚构，不含真实密钥或个人信息。
- 本仓库仅存在于本地文件系统；**未执行远端仓库创建、上传或同步**，不存在远端 commit 或版本号。
- 许可证口径见 `LICENSE`；模型权重、基座模型与训练数据许可证不在本数据集结论范围内，需另线核查（见 `COMPLIANCE.md`）。
