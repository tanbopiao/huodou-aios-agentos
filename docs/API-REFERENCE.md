# API 参考（本地骨架）

> 确权：DID-BR-000002 ｜ ZR-NODE-DC2E51C0 ｜ Ω₀⊂⊙∞⊂Ω ｜ 火斗云智AIOS（内部组件 ZONGYUAN-ROOT）
> 本文签名对照 `agentos/` 真实代码；参数名、返回结构以代码为准。占位适配器未实现外部连接，调用即抛对应异常。

## 1. 导入约定

```python
from agentos.core.base import Artifact, OperatorResult, OperatorMetadata, Operator
from agentos.core.registry import Registry, RegistryError, get_registry
from agentos.core.pipeline import Pipeline
from agentos.core.meta_loop import MetaLoop, MetaStage, MetaStageResult, MetaLoopResult
from agentos.core.lessons import LessonsLedger, LessonRecord, SCHEMA
from agentos.core.repair_round import RepairRound, RepairAction, RepairRoundResult
from agentos.core.iteration import RoundIteration, RoundSelection, IterationResult
from agentos.core.context import Context
from agentos.core.config import load_config, config_isolated_from_credentials, ConfigError
from agentos.core.storage import (
    LocalJsonStore, ExternalDatabaseAdapter, VectorStoreAdapter,
    RemoteLedgerAdapter, StorageUnavailableError,
)
from agentos.core.audit import AuditLog
from agentos.core.connectors import ConnectorUnavailableError, MCPGatewayAdapter, A2AAgentAdapter
from agentos.core.health import export_health
```

算子实现类需经注册表绑定；元数据始终来自种子台账，不在算子代码内重复维护。

## 2. core.base

### 2.1 `Artifact`（dataclass）

| 字段 | 类型 | 说明 |
|---|---|---|
| `key` | `str` | 产物键名。 |
| `payload` | `Any` | 产物载荷。 |
| `producer_id` | `int` | 产出算子 id。 |
| `schema_name` | `Optional[str]` | 关联 schema 名称，可空。 |
| `notes` | `Optional[str]` | 备注，可空。 |

方法：`to_dict() -> Dict[str, Any]`。

### 2.2 `OperatorResult`（dataclass）

| 字段 | 类型 | 说明 |
|---|---|---|
| `operator_id` | `int` | 算子 id。 |
| `code` | `str` | 算子代码标识。 |
| `status` | `str` | 算子状态枚举值。 |
| `outputs` | `Dict[str, Any]` | 算子输出键值。 |
| `artifacts` | `List[Artifact]` | 层间产物列表。 |
| `warnings` | `List[str]` | 告警 / 降级说明。 |
| `degraded` | `bool` | 是否降级执行。 |
| `blocking_reason` | `Optional[str]` | 阻塞原因，可空。 |
| `evolution_state` | `Optional[str]` | PREACTIVE 专用进化状态；禁止输出 measured 结论。 |
| `extra` | `Dict[str, Any]` | 扩展字段。 |

方法：`add_warning(message: str) -> None`；`add_artifact(artifact: Artifact) -> None`；`to_dict() -> Dict[str, Any]`。

### 2.3 `OperatorMetadata`（dataclass）

字段：`id: int`、`code: str`、`name_zh: str`、`layer: int`、`description: str`、`depends_on: List[int]`、`status: str`、`modes: Dict[str, Any]`、`input_schema: Dict[str, Any]`、`output_schema: Dict[str, Any]`、`local_state: str`、`blocking_reason: Optional[str]`。

类方法：`from_seed(cls, raw: Dict[str, Any]) -> OperatorMetadata`。

### 2.4 `Operator`（抽象基类）

- 构造：`__init__(self, meta: OperatorMetadata) -> None`。
- 属性：`id -> int`、`code -> str`、`status -> str`、`layer -> int`。
- 抽象方法：`run(self, context: Context) -> OperatorResult`。
- 结果工厂：`_make_result(self, outputs: Dict[str, Any], degraded: bool = False, warnings: Optional[List[str]] = None, evolution_state: Optional[str] = None, extra: Optional[Dict[str, Any]] = None) -> OperatorResult`。

## 3. core.registry

### 3.1 `Registry`

| 方法 | 签名 | 说明 |
|---|---|---|
| 构造 | `__init__(self, seed_path: Optional[str] = None) -> None` | 不传路径时使用默认种子台账。 |
| `raw_seed` | `raw_seed(self) -> Dict[str, Any]` | 返回原始种子字典。 |
| `register` | `register(self, operator_cls: Type[Operator]) -> Type[Operator]` | 绑定算子实现类与 id；返回类本身。 |
| `metadata` | `metadata(self, operator_id: int) -> OperatorMetadata` | 取指定算子元数据。 |
| `all_metadata` | `all_metadata(self) -> List[OperatorMetadata]` | 按 id 升序返回全部元数据。 |
| `operator_class` | `operator_class(self, operator_id: int) -> Optional[Type[Operator]]` | 取实现类，未绑定返回 `None`。 |
| `instantiate` | `instantiate(self, operator_id: int) -> Operator` | 实例化指定算子。 |
| `validate` | `validate(self) -> Dict[str, Any]` | 拓扑完整性校验（输出结构见第 11.1 节）。 |
| `by_layer` | `by_layer(self) -> Dict[int, List[OperatorMetadata]]` | 按层分组。 |
| `status_groups` | `status_groups(self) -> Dict[str, List[int]]` | 按状态分组的算子 id 列表。 |
| `topological_order` | `topological_order(self) -> List[OperatorMetadata]` | 按 layer 升序、层内 id 升序返回元数据序列。 |
| `connector_contracts` | `connector_contracts(self) -> List[Dict[str, Any]]` | 五个外部适配器的占位契约摘要（状态、阻塞能力、授权编号、方法、不持凭据、不建网络连接）。 |

异常：`RegistryError(Exception)`。

### 3.2 模块函数

`get_registry(seed_path: Optional[str] = None) -> Registry`：返回全局注册表实例。

## 4. core.pipeline

### `Pipeline`

- 构造：`__init__(self, registry: Optional[Registry] = None, audit: Optional[AuditLog] = None, mode: str = "light", config: Optional[Dict[str, Any]] = None) -> None`。
- 运行：`run(self, inputs: Optional[Dict[str, Any]] = None) -> Context`。
- 计划：`plan(self) -> List[Dict[str, Any]]`：导出调度计划（`operator_id`、`code`、`layer`、`status`、`depends_on`），顺序与 `run` 执行顺序一致。
- 行为：按层升序、层内 id 升序执行；PARKED / PREACTIVE 不阻断；缺失上游产物记录降级并继续；审计事件写入挂载的 `AuditLog`。
- 离线边界：模式非 `light / deep` 或 `runtime.network_access=True` 时构造抛 `PipelineConfigError`；不发起网络连接。

异常：`PipelineConfigError(Exception)`。

## 4.1 core.meta_loop

- `MetaStage`：枚举 `A1` 元感知、`A2` 元学习、`A3` 元吸收、`A4` 元创造、`A5` 元自治验证、`A6` 元校验、`A7` 元存储、`A8` 元修复、`A9` 元迭代。
- `MetaLoop(pipeline, audit, context, registry=None, config=None, cycle=1)`：挂载现有流水线、审计、上下文与注册表；`run(inputs) -> MetaLoopResult` 按 `STAGE_ORDER` 执行九阶段循环。
- `MetaStageResult`：导出 `stage`、`name_zh`、`status`、`summary`、`module_refs`、`operator_refs`、`outputs`、`warnings`、`evidence`、`next_stage`。
- `MetaLoopResult`：导出 `cycle`、`closed_loop`、`stages`、`state`、`audit_height`；`state` 含观测、学习、吸收/待审候选、提案、自治验收、注册表校验、存储记录、修复动作与迭代指针。
- 边界：元循环不新增业务算子；不触网；未完成外部授权前不连接数据库、RAG、远端账本、MCP/A2A 或生产监控通道。

## 4.2 core.lessons

- `SCHEMA`：账本记录 schema 版本 `AGENTOS-LESSON-LEDGER-V1`。
- `LessonRecord`：记录字段含 `lesson_id`、`created_at`、`source`、`source_ref`、`observation`、`lesson`、`confidence`、`evidence_hash`、`tags`、`status`、`boundary`；`to_dict() -> Dict[str, Any]`。
- `LessonsLedger(path=None)`：默认数据目录 `lessons/lessons.jsonl`；追加写、`fcntl` 排他锁、`fsync`；读取容错并登记坏行。
- `add(...) -> Tuple[Dict[str, Any], bool]`：规范证据载荷并计算 SHA-256；同一 `evidence_hash` 已存在时返回既有记录与 `added=False`，不重复追加。
- `extract_from_audit(audit)`：从审计回放提炼时间戳回退与坏行教训。
- `extract_from_context(context)`：按上下文降级算子与警告哈希提炼算子级教训。
- `extract_from_meta_result(result)`：把 `MetaLoopResult.state["learnings"]` 固化为 `meta_loop` 来源记录。
- `extract_all(audit=None, context=None, meta_result=None)`：组合三类离线输入；`export()` 导出 schema、路径、记录数、追加/离线边界、坏行完整性与记录列表。
- 边界：只使用本地 `AuditLog`、`Context`、`MetaLoopResult`；不发起网络连接，不调用付费模型；敏感键写入前剥离。

## 4.3 core.repair_round

- `SCHEMA`：修复轮记录 schema 版本 `AGENTOS-REPAIR-ROUND-V1`。
- `RepairAction`：字段含 `action_id`、`severity`、`scope`、`issue_key`、`diagnosis`、`proposed_fix`、`evidence_hash`、`status`（默认 `pending`）与离线边界；`to_dict() -> Dict[str, Any]`。
- `RepairRound(path=None, audit=None, max_actions=12)`：默认账本落在 `data/repair/repair-rounds.jsonl`；追加写、`fcntl` 排他锁、`fsync`，坏行登记不抛出。
- `run(checks=None, *, gate_check=None, context=None) -> RepairRoundResult`：
  - `checks` 为闸门报告列表，每项含 `name`、`pass/ok`、`reason/message`、`blockers`、`evidence`；
  - `gate_check` 可选可调用对象，返回闸门报告列表；模块先记录初始闸门结果，生成修复动作后再次调用作为复跑闸门；
  - `context` 可选，上下文降级算子会生成 `operator:<id>` 范围动作；
  - 动作按 issue 哈希去重并受 `max_actions` 上限约束；超出上限的 issue key 进入 `omitted_issue_keys`。
- `RepairRoundResult`：导出 `schema`、`round_id`、`triggered`、`gate_pass`、`failure_count`、`action_count`、`actions`、`omitted_issue_keys`、`gate_runs`、`audit_height`、`evidence_hash` 与边界。
- 边界：修复动作不代表已完成；模块不修改源码、不触发外部写入、不新增业务算子；运行时仅使用 Python 标准库。

## 4.4 core.iteration

- `SCHEMA`：轮次迭代选择 schema 版本 `AGENTOS-ROUND-ITERATION-V1`。
- `RoundIteration(state, audit=None, max_blocked_attempts=2)`：读取本地轮次状态；依赖未完成、`needs_authoring` 闸门待补齐、BLOCKED 重试超限的轮次不会被选中。
- `select() -> IterationResult`：按台账顺序确定性选择首个可执行轮次；导出 `selected`、`skipped`、`round_count`、`eligible_count`、`audit_height`、`evidence_hash`、离线边界与 `next_stage=A1`。
- `RoundSelection`：导出轮次 id、代码、任务、状态、作者补齐标记、可执行性、跳过原因、依赖结果与证据哈希。
- 边界：只做本地状态编排；不新增定时任务、不新增业务算子、不触网；BLOCKED 轮次受重试上限约束，避免失败轮次无限抢占队列。

## 5. core.context

### `Context`

| 方法 | 签名 | 说明 |
|---|---|---|
| `record_result` | `record_result(self, result: OperatorResult) -> None` | 登记结果、输出与产物；降级项记入降级表。 |
| `get_output` | `get_output(self, operator_id: int, key: str, default: Any = None) -> Any` | 读取上游算子指定输出键（深拷贝返回）。 |
| `has_output` | `has_output(self, operator_id: int, key: Optional[str] = None) -> bool` | 判断算子是否已有输出；`key` 为空时只判断算子是否存在输出。 |
| `record_missing_upstream` | `record_missing_upstream(self, operator_id: int, missing: List[str]) -> None` | 记录缺失的上游产物键。 |
| `add_artifact` | `add_artifact(self, artifact: Artifact) -> None` | 登记产物。 |
| `artifacts_for` | `artifacts_for(self, operator_id: int) -> List[Artifact]` | 取指定算子产出的产物。 |
| `results` | `results(self) -> List[OperatorResult]`（属性） | 全部结果列表。 |
| `result_for` | `result_for(self, operator_id: int) -> Optional[OperatorResult]` | 取指定算子结果，未登记返回 `None`。 |
| `degraded_operator_ids` | `degraded_operator_ids(self) -> List[int]`（属性） | 存在降级记录的算子 id 列表。 |
| `degradations` | `degradations(self) -> Dict[int, List[str]]`（属性） | 降级记录：算子 id → 缺失键 / 告警列表。 |
| `snapshot` | `snapshot(self) -> Dict[str, Any]` | 可序列化上下文快照（含 `result_count`、`degraded_operator_ids`）。 |

字段：`mode: str`、`config: Dict[str, Any]`。

## 6. core.config

| 函数 | 签名 | 说明 |
|---|---|---|
| `load_config` | `load_config(name: str, config_dir: Optional[Path] = None) -> Dict[str, Any]` | 加载 `config/<name>.json`；命中敏感键抛 `ConfigError`。 |
| `config_isolated_from_credentials` | `config_isolated_from_credentials(config: Dict[str, Any]) -> bool` | 判定配置不含敏感键与疑似凭据值。 |
| `assert_offline_config` | `assert_offline_config(config: Dict[str, Any]) -> None` | 断言离线口径：拒绝 `network_access=true` 或 `offline=false`；违规抛 `ConfigError`。 |
| `runtime_mode` | `runtime_mode(config: Dict[str, Any]) -> str` | 返回运行模式（默认 `light`）。 |

异常：`ConfigError(Exception)`。

## 7. core.storage

### 7.1 `LocalJsonStore`

- 构造：`__init__(self, base_dir: Optional[Path] = None) -> None`；默认落在 `data/local_store`。
- `put(self, namespace: str, key: str, value: Any) -> Path`
- `get(self, namespace: str, key: str, default: Any = None) -> Any`
- `list_namespace(self, namespace: str) -> Dict[str, Any]`
- `delete(self, namespace: str, key: str) -> bool`：删除已有键返回 `True`，不存在返回 `False`。

### 7.2 `LocalJsonlStore`

- 构造：`__init__(self, base_dir: Optional[Path] = None, name: str = "ledger") -> None`。
- `append(self, record: Dict[str, Any]) -> None`：追加一条 JSONL 记录。
- `read_all(self) -> List[Dict[str, Any]]`：读取全部记录。

### 7.3 占位适配器（未实现外部连接）

| 类 | 方法 | 边界 |
|---|---|---|
| `ExternalDatabaseAdapter` | `__init__(self, connection_ref: Optional[str] = None)`；`query(*args, **kwargs) -> Any`；`contract() -> Dict[str, Any]` | 调用抛 `StorageUnavailableError`；`contract()` 返回占位契约（`status`、`pending_authorization`、`methods`、`holds_credential=False`、`network_connection=False`）。 |
| `VectorStoreAdapter` | `upsert(*args, **kwargs) -> Any`；`search(*args, **kwargs) -> Any`；`contract() -> Dict[str, Any]` | 调用抛 `StorageUnavailableError`；契约字段同上。 |
| `RemoteLedgerAdapter` | `reconcile(*args, **kwargs) -> Any`；`contract() -> Dict[str, Any]` | 调用抛 `StorageUnavailableError`；契约标注授权编号 AIOS-16。 |

异常：`StorageUnavailableError(Exception)`。适配器仅保存连接 / 通道引用标识，不含凭据明文。

## 8. core.audit

### `AuditLog`

- 构造：`__init__(self, path: Optional[Path] = None) -> None`；默认 `data/audit/events.jsonl`。
- `append(self, subject: str, action: str, obj: str, result: str, evidence: Optional[Dict[str, Any]] = None, extra: Optional[Dict[str, Any]] = None) -> Dict[str, Any]`：追加一条结构化事件并返回事件字典。
- `read_all(self) -> List[Dict[str, Any]]`：读取全部事件。
- `last_event(self) -> Optional[Dict[str, Any]]`：最近一条事件，空日志返回 `None`。
- `export(self) -> Dict[str, Any]`：导出链高、只追加标志与事件列表。
- `event_count(self) -> int`：事件条数（链高）。

事件字段：`timestamp`、`subject`、`action`、`object`、`result`、`evidence`、`extra`；写入前剥离敏感字段。

## 9. core.connectors

异常：`ConnectorUnavailableError(Exception)`。

| 类 | 成员 | 边界 |
|---|---|---|
| `MCPGatewayAdapter` | 类属性 `protocol="mcp"`、`status="PARKED-NONBLOCKING"`；`__init__(self, endpoint_ref: Optional[str] = None)`；`list_tools() -> Dict[str, Any]`；`call_tool(tool_name: str, arguments: Dict[str, Any]) -> Any`；`contract() -> Dict[str, Any]` | 方法调用抛 `ConnectorUnavailableError`；契约标注 `holds_credential=False`、`network_connection=False`。 |
| `A2AAgentAdapter` | `send_message(self, target_agent: str, payload: Dict[str, Any]) -> Any`；`contract() -> Dict[str, Any]` | 调用抛 `ConnectorUnavailableError`；契约字段同上。 |

## 10. core.health

`export_health(registry: Registry, audit: Optional[AuditLog] = None, context_snapshot: Optional[Dict[str, Any]] = None) -> Dict[str, Any]`：汇总健康状态 JSON（结构见第 11.3 节）。

## 11. 配置文件键说明

### 11.1 `config/agentos.json`

| 键路径 | 类型 | 说明 |
|---|---|---|
| `brand_ref.display_name` | `str` | 对外品牌名。 |
| `brand_ref.internal_component` | `str` | 内部组件标识 ZONGYUAN-ROOT。 |
| `brand_ref.did` | `str` | 去中心化标识 DID-BR-000002。 |
| `brand_ref.node` | `str` | 节点标识 ZR-NODE-DC2E51C0。 |
| `brand_ref.anchor` | `str` | 体系锚点 Ω₀⊂⊙∞⊂Ω。 |
| `runtime.mode` | `str` | 默认运行模式 `light` / `deep`。 |
| `runtime.layers` | `List[int]` | 启用层序 1–10。 |
| `runtime.offline` | `bool` | 是否离线运行。 |
| `runtime.network_access` | `bool` | 是否允许网络访问（骨架默认关闭）。 |
| `pipeline.continue_on_parked` | `bool` | 遇 PARKED 算子是否继续流水线。 |
| `pipeline.continue_on_preactive` | `bool` | 遇 PREACTIVE 算子是否继续流水线。 |
| `pipeline.missing_upstream_degrade` | `bool` | 缺失上游产物时是否降级继续。 |
| `audit.format` | `str` | 审计日志格式（`jsonl`）。 |
| `audit.append_only` | `bool` | 审计链是否只追加。 |
| `audit.redact_sensitive_fields` | `bool` | 是否剥离敏感字段。 |

### 11.2 `config/security.json`

| 键路径 | 类型 | 说明 |
|---|---|---|
| `drift_thresholds.yellow` | `number` | 黄色漂移阈值（%），5。 |
| `drift_thresholds.orange` | `number` | 橙色漂移阈值（%），10。 |
| `drift_thresholds.red` | `number` | 红色漂移阈值（%），20。 |
| `efuse.violation_threshold` | `int` | 熔断违规计数阈值。 |
| `efuse.isolated_branch_block_main_chain_write` | `bool` | 隔离分支是否禁止写主链。 |
| `credential_policy.permission_label` | `str` | 权限标签 `600`。 |
| `credential_policy.store_fingerprint_only` | `bool` | 是否仅保存指纹。 |
| `credential_policy.plaintext_echo_disabled` | `bool` | 是否禁止明文回显。 |
| `credential_policy.tail_length` | `int` | 凭据保留末四位长度。 |
| `role_isolation.rule_namespace_separator` | `str` | 规则域分隔符 `:`。 |

配置文件不含凭据明文；凭据管理见第 12.6 节。

## 12. security 模块

### 12.1 `merkle_dag.py`

- 函数：`block_hash(block_id: str, payload: Any, parents: List[str]) -> str`（多父 Merkle-DAG 父块哈希并入载荷摘要）。
- `ChainBlock`（dataclass）：`block_id: str`、`payload: Any`、`parents: List[str]`、`hash: str`；线性链场景 `parents` 为单元素前一块 id。
- `ChainVerification`（dataclass）：`ok: bool`、`chain_root: str`、`tampered: List[str]`、`missing: List[str]`、`detail: List[str]`。
- `MerkleChain`：
  - `__init__(self) -> None`
  - `height(self) -> int`
  - `chain_root(self) -> str`
  - `append(self, block_id: str, payload: Any) -> ChainBlock`：线性追加（父块为链尾）。
  - `append_dag(self, block_id: str, payload: Any, parents: List[str]) -> ChainBlock`：多父 DAG 追加；父块必须已存在。
  - `blocks(self) -> List[ChainBlock]`
  - `verify(self, blocks: Optional[List[ChainBlock]] = None) -> ChainVerification`：校验父块存在性、哈希匹配与重复 id。
  - `export(self) -> Dict[str, Any]`

### 12.2 `efuse.py`

- `FusedBranch`（dataclass）：`branch_id: str`、`violations: List[str]`、`isolated: bool`、`reason: str`、`violation_count: int`。
- `EfuseController`：
  - `__init__(self, threshold: int = 1) -> None`
  - `fused_branches(self) -> Dict[str, FusedBranch]`
  - `evaluate(self, branch_id: str, violations: List[str]) -> FusedBranch`
  - `write_to_main_chain(self, branch_id: str, record: str) -> bool`
  - `main_chain_intact(self) -> bool`
  - `export(self) -> Dict[str, object]`

### 12.3 `zkp.py`

- 异常：`ZKPNotImplementedError(Exception)`。
- `commitment(public_inputs: Dict[str, Any]) -> str`：公开输入规范序列化后的承诺哈希。
- `CommitmentCheck`（dataclass）：`subject_id: str`、`verified: bool`、`violations: List[str]`。
- `verify_commitments(commitments: List[Dict[str, Any]], public_inputs: Dict[str, Any]) -> List[CommitmentCheck]`。
- `prove(statement: Dict[str, Any]) -> str`；`verify_proof(proof: Dict[str, Any], public_inputs: Dict[str, Any]) -> bool`：完整证明电路与可信设置未引入，属占位边界。

### 12.4 `role_isolation.py`

- `Leak`（dataclass）：`agent_id: str`、`leaked_rule: str`、`rule_domain: str`。
- `IsolationReport`（dataclass）：`isolated: bool`、`cross_domain_leaks: List[Leak]`。
- `parse_rule(rule: str) -> tuple[str, str]`：拆分 `域:规则`。
- `check_isolation(rule_domains: List[Dict[str, object]], allowed_domains: Optional[Dict[str, List[str]]] = None) -> IsolationReport`。

### 12.5 `drift_gate.py`

- `DriftVerdict`（dataclass）：`drift_rate: float`、`level: str`（`blue / yellow / orange / red`）、`thresholds: Dict[str, float]`、`exceeded: bool`。
- `classify(drift_rate: float) -> DriftVerdict`。
- `gate(drift_rate: float) -> Dict[str, object]`：返回 `drift_rate`、`level`、`exceeded`、`thresholds`。

### 12.6 `credentials.py`

- 异常：`CredentialPolicyError(Exception)`。
- `CredentialRef`（dataclass）：`credential_id: str`、`fingerprint: str`、`tail: str`、`permissions: Dict[str, bool]`；方法 `masked_display() -> str`、`to_dict() -> Dict[str, object]`。
- `register(credential_id: str, secret: str) -> CredentialRef`：仅登记指纹与末四位，不保存原文。
- `assert_no_secret(value: object, field_name: str = "value") -> None`：递归断言对象不含敏感键或疑似凭据原文，命中抛异常。
- `check_permission(ref: CredentialRef, action: str) -> bool`：600 权限辅助判定。

## 13. CLI 命令、参数与退出码

入口：`python -m agentos.cli <command>`。

| 命令 | 参数 | 退出码 | 输出 |
|---|---|---|---|
| `registry list` | 无 | `0` | 文本表格：ID、CODE、层、STATUS、DEP；末行汇总 `total / active / preactive / parked`。 |
| `validate` | 无 | `0` 当 `ok=true`；否则 `1` | 校验结果 JSON（见 13.1）。 |
| `run` | `--mode {light,deep}`，默认 `light` | `0` | 运行汇总 JSON（见 13.2）。 |
| `meta-loop` | `--budget-seconds`、`--tests-green` | `0` | A1–A9 元循环结果 JSON。 |
| `repair-round` | `--budget-seconds` | `0` | A8 闸门红本地修复轮结果 JSON。 |
| `iterate` | `--state` | `0` | 按依赖、作者补齐标记与重试上限自驱认领下一轮的 JSON。 |
| `health` | 无 | `0` 当 `ok=true`；否则 `1` | 健康状态 JSON（见 13.3）。 |
| `status` | 无 | 同 `health` | `health` 的别名。 |
| 未识别命令 | — | `2` | 打印帮助。 |

### 13.1 `validate` 输出字段

`ok: bool`、`errors: List[str]`、`warnings: List[str]`、`operator_count: int`、`layers: List[int]`、`drift_thresholds: Dict[str, float]`。

### 13.2 `run` 输出字段

| 字段 | 类型 | 说明 |
|---|---|---|
| `mode` | `str` | 本次运行模式。 |
| `executed` | `int` | 已登记结果的算子条数。 |
| `degradations` | `Dict[int, List[str]]` | 各算子降级记录。 |
| `audit_height` | `int` | 审计事件条数。 |
| `context` | `Dict[str, Any]` | 上下文快照。 |

### 13.3 `health` 输出结构

| 字段 | 类型 | 说明 |
|---|---|---|
| `brand` | `Dict[str, str]` | `display_name`、`display_name_en`、`internal_component`、`did`、`node`、`anchor`。 |
| `registry.operator_count` | `int` | 算子总数（27）。 |
| `registry.validation` | `Dict[str, Any]` | 同 `validate` 输出结构。 |
| `registry.active_local` | `List[int]` | ACTIVE-LOCAL 算子 id。 |
| `registry.preactive` | `List[int]` | PREACTIVE 算子 id。 |
| `registry.parked_nonblocking` | `List[int]` | PARKED-NONBLOCKING 算子 id。 |
| `operators` | `Dict[str, Dict[str, Any]]` | 以算子 id（字符串）为键；值含 `code`、`name_zh`、`layer`、`status`、`depends_on`、`blocking_reason`。 |
| `audit.chain_height` | `int` | 审计链高度。 |
| `release` | `Dict[str, Any]` | 发布口径：`version`（`0.1.0-local`）、`maturity`（`local-skeleton`）、`production_ready=False`、`offline=True`、`network_access=False`。 |
| `connectors` | `List[Dict[str, Any]]` | 五个外部适配器占位契约（同 `Registry.connector_contracts()`）。 |
| `context` | `Dict[str, Any]` | 传入的上下文快照（可为空对象）。 |
| `ok` | `bool` | 注册表校验是否通过；决定退出码。 |

## 14. 异常类型速查

| 异常 | 模块 | 触发边界 |
|---|---|---|
| `RegistryError` | `core.registry` | 注册表绑定 / 元数据异常。 |
| `ConfigError` | `core.config` | 配置缺失或含敏感键。 |
| `StorageUnavailableError` | `core.storage` | 外部数据库 / 向量库 / 远端账本占位被调用。 |
| `ConnectorUnavailableError` | `core.connectors` | MCP / A2A 占位被调用。 |
| `ZKPNotImplementedError` | `security.zkp` | 未实现的证明电路边界。 |
| `CredentialPolicyError` | `security.credentials` | 凭据策略违规（空凭据、敏感键 / 疑似原文进入输出）。 |
