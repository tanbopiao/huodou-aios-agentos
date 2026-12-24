# 风险矩阵（本地骨架）

> 确权：DID-BR-000002 ｜ ZR-NODE-DC2E51C0 ｜ Ω₀⊂⊙∞⊂Ω ｜ 火斗云智AIOS（内部组件 ZONGYUAN-ROOT）
> 风险口径沿用白皮书第 7.1 节 R-1…R-10；下表补充本地骨架模块落点。可能性 / 影响为既有评审口径，不在骨架内新增量化模型。

## 1. 风险表

| 编号 | 风险项 | 类别 | 可能性 | 影响 | 缓解措施 | 状态 | 骨架对应模块 / 落点 |
|---|---|---|---|---|---|---|---|
| R-1 | 自治规则越界进入内核改造，破坏分层边界 | 技术 / 合规 | 中 | 高 | 边界铁律写入架构评审；内核改动独立立项与合规核查；控制平面保持用户态。 | 已设约束，持续巡检 | `docs/ARCHITECTURE.md` §1.2；`agentos/` 全部为用户态代码；无内核模块 / `.config` 改动。 |
| R-2 | 凭据泄露（令牌 / 密钥入日志、台账或交付物） | 安全 / 合规 | 中 | 高 | 凭证域隔离、600 权限、零回显；交付前密钥与敏感串扫描；只记录指纹 / 末四位。 | 已设约束 | `security/credentials.py`；`core/config.py` 敏感键扫描；`core/audit.py` 写入前字段剥离；`tests/test_security_rules.py`、`tests/test_config_isolation.py`。 |
| R-3 | CTE 预激活被误判为闭环，等级声明高于实测 | 技术 / 声誉 | 中 | 中 | 声明与实测分离；状态机前置依赖未满足前不输出 measured 结论；台账如实标注。 | 持续治理 | `operators/layer05_cte/`；`OperatorResult.evolution_state`；`tests/test_preactive_state.py`；`docs/ROADMAP.md` §6。 |
| R-4 | 镜像 / 组件许可证合规遗漏（copyleft、SBOM 缺失） | 法律 / 合规 | 中 | 中 | 部署前 SBOM 清单；静态 / 动态链接判定；模型与数据许可证另线核查。 | 待部署前补齐 | `docs/DEPLOYMENT.md` §6；`pyproject.toml` 依赖声明；`dataset/` 许可证卡片。 |
| R-5 | 未授权远端部署（SSH 类连接中枢 / 官网主机） | 安全 / 合规 | 低 | 高 | 禁止 SSH / SCP / SFTP / rsync-ssh / sshpass / paramiko / asyncssh；远端操作须本人逐案书面审批；本轮仅本地静态交付。 | 已设约束 | `core/storage.py`、`core/connectors/__init__.py` 占位异常；`deploy/RUNBOOK.md` 通道清单与未执行操作类别。 |
| R-6 | 云端签名凭据缺失导致上报被误标为成功 | 技术 / 声誉 | 中 | 中 | 凭据未就位保持 dry-run；回执如实标注未签名 / 未上报；不伪造成功回执。 | 已设约束 | `core/health.py` 以 `registry.validate().ok` 为 `ok`；审计事件不含凭据；骨架不实现远端上报。 |
| R-7 | 通道不可达未降级，任务阻塞或误调付费额度 | 运营 / 技术 | 中 | 中 | 通道状态台账与降级候选库；失败快速跳过；付费额度禁用；不可达通道登记原因。 | 持续巡检 | `core/connectors/__init__.py` 状态标注；`core/pipeline.py` 缺失上游降级继续；`core/storage.py` 占位异常非静默降级。 |
| R-8 | 基线 / 账本被并发写或历史条目被改写 | 技术 / 合规 | 低 | 高 | 账本只追加、单写者串行；历史缺口不改写，批准后追加补齐；多父 Merkle-DAG 父块存在性、哈希匹配与重复 id 校验。 | 已设机制 | `core/audit.py` 追加式 JSONL；`security/merkle_dag.py` 多父 DAG 哈希与校验；`tests/test_merkle_chain.py`、`tests/test_security_extra.py`。 |
| R-9 | 多形态部署资源超配或隔离不足 | 技术 | 中 | 中 | 部署前压测体积 / 启动 / 内存；namespace / cgroup 限额；镜像只读基准层。 | 待压测数据 | `docs/DEPLOYMENT.md` §2–§5；`deploy/docker-compose.yml` 资源限额示例；实测数据采集属 M3 前置。 |
| R-10 | 角色 / 人设规则串扰导致漂移与崩坏 | 声誉 / 技术 | 中 | 中 | 角色元规则隔离；漂移阈值分级告警；关键帧一致性质检。 | 模块在位，持续运行 | `security/role_isolation.py`；`security/drift_gate.py`；算子 op26、op27；`tests/test_security_rules.py`。 |
| R-11 | 占位适配器被误读为生产可用（本地骨架专属风险） | 技术 / 声誉 | 中 | 中 | 状态枚举与阻塞原因在注册表、健康 JSON 中显式标注；占位方法被调用时抛明确异常；`contract()` 显式标注不持凭据、不建网络连接；测试断言占位边界、错误路径与权限边界；文档区分本地可推进与授权 / 挂起项。 | 已设约束，随测试持续复核 | `core/storage.py`、`core/connectors/__init__.py`；`registry_seed/operators_27.json` 的 `status` 与 `blocking_reason`；`tests/test_storage_placeholders.py`、`tests/test_parked_operators.py`、`tests/test_connector_contracts.py`、`tests/test_dataset_parity.py`；`docs/OPERATOR-CATALOG.md`、`docs/API-REFERENCE.md` §7、§9。 |

## 2. 风险与状态口径对应

- `ACTIVE-LOCAL`：本地可推进，骨架内有最小可运行逻辑。
- `PREACTIVE`：CTE 预激活，measured 结论暂不输出。
- `PARKED-NONBLOCKING`：外部依赖未授权或进化域未唤醒；只留接口边界，不伪装生产完成。
- `PENDING-AUTHORIZATION`：待授权与资源就位的跨切面基础设施（生产库、SSO/RBAC、向量 RAG、监控大盘、高可用、E3 连接器）。

## 3. 复核纪律

- 风险状态变化须与路线图任务（`docs/ROADMAP.md`）和算子台账状态一致；不得在文档中把挂起 / 预激活项改写为已上线。
- 新增依赖、外部连接器或部署形态时，先补充对应风险条目、模块落点与测试断言，再纳入交付。
- 本文不替代法律意见；许可证与合规结论以法务与中枢裁决为准。
