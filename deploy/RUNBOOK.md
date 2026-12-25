# 运行手册（本地骨架）

> 确权：DID-BR-000002 ｜ ZR-NODE-DC2E51C0 ｜ Ω₀⊂⊙∞⊂Ω ｜ 火斗云智AIOS（内部组件 ZONGYUAN-ROOT）
> 适用范围：`agentos-project` 本地骨架在裸机 / 容器 / 虚拟机上的启动、核验、升级回滚与灾备。本手册不含远端部署动作。

## 1. 部署前核验

### 1.1 依赖核验

| 项 | 要求 | 核验命令 |
|---|---|---|
| Python 运行时 | Python 3（代码仅用标准库） | `python3 --version` |
| 测试工具（仅开发 / 构建） | pytest ≥ 7.0 | `python3 -m pytest --version` |
| 运行时第三方库 | 无 | 骨架 `dependencies = []`，见 `pyproject.toml` |

### 1.2 路径核验

- 工程根目录：部署单元 `WorkingDirectory`、compose `context` 指向的实际绝对路径须一致。
- 配置目录：`config/agentos.json`、`config/security.json` 存在且不含敏感键（`load_config` 命中敏感键会抛 `ConfigError`）。
- 运行数据目录：`data/audit/`（审计 JSONL）、`data/local_store/`（本地 JSON 台账）；容器形态通过卷挂载持久化。
- 种子台账：`registry_seed/operators_27.json`；注册台账副本 `dataset/registry/operators_registry.json`。

### 1.3 权限与凭据域

- 运行使用专用非特权用户；凭据文件权限 **600**，与配置、日志、台账目录分离。
- 骨架代码与配置中不出现令牌、密钥、PAT、邀请码或真实客户数据；输出对象经 `credentials.assert_no_secret` 递归断言。
- 禁止把凭据写入镜像层、compose 文件、systemd 单元、日志或交付文档。

### 1.4 隔离核验

- 裸机：专用用户 + 最小文件权限；必要时配置 cgroup CPU / 内存限额。
- 容器：namespace / cgroup 隔离；数据落卷；镜像基准层只读。
- 虚拟机：虚拟硬件边界 + Guest OS 内进程权限隔离。
- 详见 `docs/DEPLOYMENT.md` §2–§5。

### 1.5 备份与回滚前置

- 备份对象：`data/audit/`、`data/local_store/`、`config/`、`registry_seed/`、`dataset/`（只读卡片与台账）。
- 回滚依据：上一版本工程文件快照 + 本地台账 / 审计链；审计链只追加，历史条目不改写。
- 升级前先完成一次快照（见第 6 节）。

## 2. 启动与健康检查

### 2.1 裸机 / 虚拟机（本地）

```bash
# 1. 测试套件复核
python3 -m pytest -q

# 2. 注册表拓扑校验（ok=true 退出码 0；否则退出码 1）
python -m agentos.cli validate

# 3. 健康状态导出（ok=true 退出码 0；否则退出码 1）
python -m agentos.cli health

# 4. 可选：用内置合成夹具跑一遍流水线
python -m agentos.cli run --mode light
```

### 2.2 容器（compose 示例）

```bash
# 构建并以健康检查命令启动（Dockerfile 构建阶段已跑 pytest 与 validate）
docker compose -f deploy/docker-compose.yml up --build

# 单独查看健康输出
docker compose -f deploy/docker-compose.yml run --rm agentos-skeleton \
  python -m agentos.cli health
```

### 2.3 健康判定

- `health` / `status` 输出 `ok: true` 且退出码 `0`：注册表拓扑校验通过。
- `ok: false`：按 `registry.validation.errors` 修正；`warnings` 为非阻断提示。
- 算子状态分组：`registry.active_local`、`registry.preactive`、`registry.parked_nonblocking`；逐算子阻塞原因见 `operators.<id>.blocking_reason`。
- 输出结构字段见 `docs/API-REFERENCE.md` §13.3。

### 2.4 运行时预算核验

- 部署前读取 `config/agentos.json` 的 `runtime.max_rounds`、`timeout_seconds`、`max_output_bytes`、`max_artifact_bytes`；非正数或空工具名应在配置校验阶段拒绝。
- `RuntimeBudget` 负责轮次、耗时、输出字节、产物字节和工具准入；超限后停止运行并保留 `stop_reason`，不继续调用下游工具。
- `CompletionJudge` 只依据产物、证据哈希、测试结果、配置有效性和阻塞清单判定完成；模型完成自述仅作为备注，不作为放行依据。
- 本轮本地骨架未把预算状态持久化到生产运行时；流水线装配、终止原因审计落盘和实例恢复留待后续离线增量。

## 3. 日志与状态位置

| 内容 | 默认位置 | 说明 |
|---|---|---|
| 审计事件 JSONL | `data/audit/events.jsonl` | 只追加；字段含时间、主体、对象、动作、结果、依据；写入前剥离敏感字段。 |
| 本地 JSON 台账 | `data/local_store/<namespace>/<key>.json` | `LocalJsonStore` 命名空间隔离的键值存储。 |
| 健康 JSON | CLI 标准输出；不落固定文件 | 可由外部编排采集，骨架内未实现监控大盘。 |
| 算子元数据与阻塞原因 | `registry_seed/operators_27.json` | 台账唯一事实源；代码只绑定实现类。 |

## 4. 升级步骤（用户态版本替换）

1. 备份当前 `data/`、`config/`、工程源码（第 6 节）。
2. 替换用户态工程文件；不修改内核、不安装内核模块、不改内核 `.config`。
3. 重新执行 `pytest -q` 与 `validate`；通过后再切换运行实例。
4. 审计链继续追加；不覆盖历史分册，历史缺口不改写。
5. 容器形态：构建新镜像版本，基准只读层不变，切换实例层。

## 5. 回滚步骤

1. 停止当前运行实例（裸机停止服务；容器停止对应服务；VM 回退快照或镜像版本）。
2. 恢复上一版本工程文件与备份的 `data/` 目录。
3. 执行 `validate` 与 `health`，确认链高、拓扑与状态分组一致。
4. 重新启动实例；若台账或审计链存在冲突，保持追加记录，不就地改写历史条目。

## 6. 灾备快照流程

1. **快照前**：确认无正在写入的流水线实例；记录当前 `health` 输出（含 `audit.chain_height`）。
2. **备份范围**：`data/audit/`、`data/local_store/`、`config/`、`registry_seed/`、`dataset/`、工程源码与 `deploy/`、`docs/`。
3. **完整性校验**：Merkle-DAG 链哈希校验（`security.merkle_dag.MerkleChain.verify`）；审计事件条数与健康输出 `chain_height` 对账。
4. **归档**：备份介质与运行目录分离；离线归档保留版本标识与时间戳。
5. **恢复演练**：在隔离环境恢复备份 → 跑 `validate` / `health` → 确认降级记录与阻塞原因可读。

## 7. 远端通道清单与状态口径

### 7.1 通道范围

| 通道 | 骨架内状态 | 说明 |
|---|---|---|
| ModelScope | 占位未接入 | 模型 / 数据集远端发布属授权后事项；骨架不发起上传。 |
| AtomGit | ATOMGIT-PRIVATE-PUSHED | AgentOS 私有镜像 `zongyuangen/huodou-aios-agentos` 已推送 main；凭据不入仓。 |
| Gitee | PARKED-NONBLOCKING | 同上；凭据不入仓、不回显明文。 |
| GitHub | 外部体系既有通道；骨架内连接器仍为占位 | 本骨架不实现 Git 推送；通道状态以外部体系台账为准。 |
| 官网 | 占位未接入 | 官网静态产物打包属 AIOS-3；远端发布未执行。 |
| Hugging Face | 不纳入 | 不可达，不登记为候选通道。 |
| Kaggle | 不纳入 | 不可达，不登记为候选通道。 |

### 7.2 未授权通道纪律

- 存储、连接器占位被调用时抛 `StorageUnavailableError` / `ConnectorUnavailableError`，不做静默降级。
- 通道不可达时失败快速跳过；不强行调用付费额度；不可达原因登记在算子 `blocking_reason` 或路线图任务备注。

## 8. 本轮未执行的远端操作类别

以下动作在本次骨架交付中**均未执行**，文档与回执不得表述为已完成：

- 未创建任何远端仓库（Git / 模型 / 数据集站点）。
- 未上传数据集、模型权重或镜像制品；未推送镜像到制品 registry。
- 未部署 Studio / 在线服务；未配置生产环境 secrets 或环境凭据。
- 未发起 SSH / SCP / SFTP / rsync-ssh / sshpass / paramiko / asyncssh 连接；远端操作须本人逐案书面审批。
- 未接入生产库、SSO/RBAC、向量 RAG、监控大盘、高可用或 E3 连接器（`PENDING-AUTHORIZATION`）。
- 未新建或修改定时任务；既有自治循环 `<internal-cron-id>`（`0 */3 * * *`，Asia/Shanghai，Active）仅被只读引用。

## 9. 常见问题对照

| 现象 | 可能原因 | 处理 |
|---|---|---|
| `validate` 返回 `ok: false` | 算子数量 / id / 依赖 / 层级 / 状态非法 | 按 `errors` 修正种子台账或实现绑定；不改写测试口径。 |
| 占位适配器抛 `StorageUnavailableError` / `ConnectorUnavailableError` | 外部能力处于未授权边界 | 核对路线图授权项（AIOS-6…AIOS-11）；不在骨架内伪造外部连接。 |
| 配置加载抛 `ConfigError` | 配置文件缺失或含敏感键 | 移除敏感键；凭据迁移到独立凭证域。 |
| 流水线出现降级记录 | 上游产物缺失或算子处于挂起 / 预激活 | 查看 `degradations` 与算子 `blocking_reason`；降级不阻断本地流水线。 |
| 容器重建后数据丢失 | 数据未挂卷 | 检查 `data/audit`、`data/local_store` 卷挂载；持久状态不得落在容器可写层。 |
