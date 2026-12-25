# 火斗云智AIOS · AgentOS 本地独立仓库

> 锚定：Ω₀⊂⊙∞⊂Ω ｜ DID-BR-000002 ｜ ZR-NODE-DC2E51C0 ｜ 品牌：火斗云智AIOS（Huodou Cloud AIOS）

本仓库是 AgentOS 本地工程的离线 Git 快照，包含运行时代码、算子数据集、测试、文档、部署骨架、路线台账、待办队列和交付回执。**远端为 AtomGit 仓库：https://atomgit.com/zongyuangen/huodou-aios-agentos （可见性以远端实测为准：2026-12-25 经 AtomGit API 核对为 public；可见性变更须本人书面确认）。**

## 基线状态

- 测试：`python3 -m pytest -q` → **186 passed**，0 failed、0 errors。
- 算子台账：27 条，ACTIVE-LOCAL 17、PREACTIVE 2、PARKED-NONBLOCKING 8。
- 成熟度：`0.1.3` / `local-skeleton`；`production_ready=false`、`offline=true`、`network_access=false`。
- 外部数据库、向量 RAG、远端账本、MCP/A2A、RBAC、监控大盘、HA 均为占位契约，未建立网络连接。
- **运行时证据绑定（R1 已收口）**：`agentos run` 输出 `evidence` 块，绑定产物 sha256、来源算子、审计事件数、预算状态、阻塞清单与完成判定；op18 归档算子登记真实产物 `merkle_dag_snapshot`。

## 目录

| 路径 | 内容 |
|---|---|
| `agentos/` | 核心运行时、安全模块、27 算子实现 |
| `tests/` | 注册表拓扑、schema、流水线 e2e、存储占位、安全规则等测试 |
| `dataset/` | 算子数据集 registry、schema、samples、fixtures 与合规说明 |
| `docs/` | 架构、API、部署、算子目录、风险矩阵、路线与白皮书 |
| `deploy/` | Dockerfile、compose、systemd 与运行手册骨架（未推送镜像） |
| `config/` | 本地离线配置；凭据域与业务配置分离 |
| `examples/` | 本地流水线示例 |
| `registry_seed/` | 27 算子种子台账 |
| `receipts/` | 工程与白皮书交付回执 |
| `roadmap/` | 进化路线台账、AIOS 待办队列（JSON + Markdown） |
| `evolution/` | 进化养料层：候选主账、去重索引、拒绝台账、养料清单 |
| `products/` | 产品线成果归档：`products/zrcode/`（OpenCode 改造线：访客门禁、多端接入配置包、实施记录） |
| `tools/feed_s0_collect.py` | S0 本地运行证据采集器（离线、只追加、默认每轮 12 条） |
| `tools/refresh_manifest.py` | 就地刷新 `manifest.json` 文件清单与指纹（可 `--check` 校验漂移） |
| `tools/build_local_repo.py` | 历史整仓快照构建器（依赖旧工程目录，日常不再使用） |
| `manifest.json` | 文件清单、字节数、SHA-256 与测试基线 |

## 本地命令

```bash
# 测试
python3 -m pytest -q

# 采集 S0 养料（离线，只追加；--dry-run 只看不写）
python3 tools/feed_s0_collect.py --cap 12 --json

# 刷新 manifest 清单与指纹（--check 只校验漂移）
python3 tools/refresh_manifest.py --with-tests
```

## 一键安装（pip / CLI）

仓库可打包为 wheel 安装，装好即得 `agentos` 命令行工具（离线骨架 local-skeleton，非生产系统）：

```bash
# 本地构建并安装
python3 -m pip wheel --no-deps -w dist .
python3 -m pip install dist/huodou_aios_agentos-0.1.3-py3-none-any.whl

# 安装后可用命令（全部离线运行）
agentos status          # 品牌与版本信息
agentos health          # 健康检查
agentos registry list   # 27 算子台账
agentos validate        # 注册表校验
agentos meta-loop       # A1–A9 元自治循环结果 JSON
agentos repair-round    # A8 闸门红本地修复轮结果 JSON
agentos iterate         # A9 按依赖与重试上限自驱认领下一轮 JSON
```

安装布局下，种子台账与离线配置随包分发；仓库布局优先，包内副本兜底。数据目录缺省回退 `~/.agentos/data`，可用 `AGENTOS_SEED_PATH` 环境变量覆盖种子路径。

## 授权

本作品采用「火斗云智AIOS 公共许可 V1.0」（见 LICENSE 文件）：以 Apache License 2.0 为基础许可，叠加品牌保护附加条款——再分发必须保留品牌标识与 DID 锚点，禁止去标/白标，禁止冒名多租户 SaaS 转售。品牌合作与去标部署授权请联系版权方。

## 待办优先级

详见 `roadmap/aios-backlog-20261224.md`。本地可推进项已按轮次收口（2026-12-25，R1–R14 全部 DONE；R15 待续）：

1. ~~AIOS-5 文档一致性自检~~（R4 收口）；
2. ~~E2 证据包绑定~~（R1 收口）；
3. ~~AIOS-2 部署清单、AIOS-4 算子台账收尾~~（R3/R2 收口）；
4. ~~运行时预算闸门与完成判定器~~（7f98db7 落地，R6 加固）；
5. ~~离线端到端场景样例与 pytest~~（R9 收口；R14 A9 轮次自驱认领收口；当前测试基线 186 passed）。

授权后再推进 E3 连接器、生产库、SSO/RBAC、向量 RAG、监控大盘和 HA；CTE 进化域、容器化、云端训练、Gitee/AtomGit、腾讯文档链接保持挂起非阻断。

## 边界

- 外部写入 0；付费 API 0；不新增定时任务；不虚构纯度、命中率、漂移率、延迟或并发指标。
- 凭据不进入仓库、台账、日志、消息或产物；仓库内只允许指纹与末四位口径。
- 远端为 AtomGit 仓库（可见性按远端实测记录，变更须本人书面确认）；官网部署和云端上报另行处理。
