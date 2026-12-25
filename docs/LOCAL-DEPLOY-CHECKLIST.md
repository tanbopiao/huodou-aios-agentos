# 本地部署清单（R3 · 可逐项打勾）

> 确权：DID-BR-000002 ｜ ZR-NODE-DC2E51C0 ｜ Ω₀⊂⊙∞⊂Ω ｜ 火斗云智AIOS AgentOS
> 范围：**仅本地 / 单机自托管**。不含远端部署、不含 SSH 流程、不含制品仓库推送、不含生产库或向量库接入。
> 上位文档：`docs/DEPLOYMENT.md`（形态选型）、`deploy/RUNBOOK.md`（运行手册）、`deploy/systemd/agentos.service`（单元示例）。

## 1. 目录与权限基线

| 路径 | 用途 | 建议权限 | 说明 |
|---|---|---|---|
| `<ROOT>/` | 工程根 | `755` | 只放代码、配置、文档 |
| `<ROOT>/.venv/` | 虚拟环境 | `755` | 不进仓（`.gitignore` 已忽略） |
| `<ROOT>/config/` | `agentos.json` / `security.json` | `644` | 只读配置，不含凭据 |
| `<ROOT>/data/` | 台账、审计 JSONL、快照、产物 | `750` | 已忽略进仓；与代码分离 |
| `<CRED>/` | 凭据域（工程目录**之外**） | `700` 目录 / `600` 文件 | 令牌只落此处，不进仓库、进台账、进日志 |
| `<ROOT>/receipts/` | 交付回执 | `644` | 只追加，不改历史 |

核验：

```bash
test -d data && stat -c '%a %n' data .venv config 2>/dev/null
test -z "$(find . -name '*.env' -not -path './.git/*')" && echo "cred-in-repo: NONE"
```

## 2. 离线安装（无外网、无第三方运行时依赖）

运行时仅用 Python 标准库；开发/测试依赖见 `requirements-dev.txt`。

```bash
# 2.1 建虚拟环境（Python 3.10+）
python3 -m venv .venv && . .venv/bin/activate
python -c "import sys; assert sys.version_info >= (3,10); print(sys.version)"

# 2.2 在线机器预下载 wheel（含离线依赖），拷入 <ROOT>/wheels/
pip download -r requirements-dev.txt -d wheels/

# 2.3 目标机离线安装（禁止联网拉包）
pip install --no-index --find-links wheels/ -e .
pip install --no-index --find-links wheels/ pytest jsonschema

# 2.4 不安装也可直接跑（源码模式，等价口径）
PYTHONPATH=. python -m agentos.cli health
```

验收：`agentos --help` 或 `PYTHONPATH=. python -m agentos.cli --help` 正常输出子命令 `registry/validate/run/meta-loop/repair-round/iterate/health/status`。

## 3. 部署前四项核验

```bash
python3 -m pytest -q                                   # 1) 测试全绿（基线：186 passed）
PYTHONPATH=. python -m agentos.cli validate            # 2) 拓扑校验 ok=true
PYTHONPATH=. python -m agentos.cli health | tail -20    # 3) 健康 ok=true；离线口径见 release.offline / release.network_access / release.production_ready
PYTHONPATH=. python -m agentos.cli run 2>&1 | tail -5    # 4) 合成夹具跑通（可选）
```

口径硬约束：`release.offline=true`、`release.network_access=false`、`release.production_ready=false` 三个字段**不得**被改写成 true 来"美化"状态；只有完成授权项（生产库、RBAC、RAG、监控、HA）后另行评审才改。

## 4. systemd 托管（裸机 / 虚拟机）

```bash
sudo install -m 755 deploy/systemd/agentos.service /etc/systemd/system/agentos.service
# 按目标机修改：User/Group（专用非特权用户）、WorkingDirectory、Python 路径
sudo systemctl daemon-reload
sudo systemctl enable --now agentos.service
systemctl status agentos.service --no-pager
journalctl -u agentos.service -n 50 --no-pager
```

要点：用户态服务，不请求特权端口、不申请 `CAP_*`、业务自治规则不进内核；网络默认离线（`AGENTOS_OFFLINE=true`）。

## 5. 容器形态（可选）

```bash
docker compose -f deploy/docker-compose.yml build   # 构建阶段已内置 pytest 与 validate
docker compose -f deploy/docker-compose.yml up -d
docker compose -f deploy/docker-compose.yml ps
```

要点：容器共享宿主内核，属用户态裁剪，**不是**内核裁剪形态；数据卷挂宿主 `data/`。

## 6. 备份与回滚

| 动作 | 命令 | 校验 |
|---|---|---|
| 变更前快照 | `tar czf /backup/agentos-$(date +%Y%m%dT%H%M).tgz config data registry_seed dataset receipts deploy docs`（工程源码由 git 版本跟踪；备份范围与 RUNBOOK §1.5/§6 对齐） | `tar tzf` 可列出清单 |
| 快照指纹 | `sha256sum /backup/agentos-*.tgz > /backup/agentos.sha256` | 回滚前 `sha256sum -c` |
| 代码回滚 | `git -C <ROOT> reset --hard <上一版 commit>` | `git log --oneline -1` 对齐 |
| 数据回滚 | 停服 → 解包覆盖 `data/` → 起服 | `health` 的 `audit.chain_height` 不回退（审计只追加） |
| 回滚失败 | 保持停服，保留现场 `data/` 与 `journalctl` 输出 | 不伪造连续性，按回执如实登记 |

## 7. 禁止项（本地轮次硬边界）

1. 不把令牌、私钥、`.env`、合同全文、PII 写入仓库、台账、日志、消息、产物与回执。
2. 不推送制品仓库、不发布到官网、不开放公网入口（需人工确认）。
3. 不接入生产库、向量库、SSO/RBAC、监控大盘、HA——保持 `PENDING-AUTHORIZATION`。
4. 不改写历史审计 JSONL 与已锁回执；只追加。
5. 不用付费模型额度跑本地轮次。

## 8. 清单勾选（每轮补齐后复核）

- [x] 目录与权限基线核验通过
- [x] 离线安装路径可复现（`--no-index`）
- [x] pytest / validate / health / run 四项绿
- [x] systemd 单元示例与 runbook 一致
- [x] 备份与回滚步骤齐全且可执行
- [x] 凭据明文扫描为空
- [x] 授权项仍为占位，未被提前激活

> 勾选不代表远端可用：本清单仅证明"本地可交付、可回滚、可复核"。
