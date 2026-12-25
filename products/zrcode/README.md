# products/zrcode —— zrcode 访客产品面（OpenCode 改造线）成果归档

> 归档日期：2026-12-25 ｜ 来源线：自研智能体平台·网页版（OpenCode 改造线） ｜ 状态：已上线，公网复验全绿

本目录归档 zrcode 访客产品面（基于 OpenCode 改造）的完整成果：安全收权基线、模型池梯队、访客 AI 挑战门禁、多端接入配置包。所有代码与配置为脱敏归档版，凭据一律不入库（密钥仅存于部署机本地文件）。

## 一、成果清单（与装配口径对应）

| # | 成果 | 归档位置 | 状态 |
|---|------|----------|------|
| 1 | 安全收权（permission 白名单 + 锁内核降权 zrvisitor） | 部署机侧（不涉代码归档） | 生效 |
| 2 | 残余面实测封死（访客工具面取不到凭据） | 部署机侧实测记录 | 生效 |
| 3 | P0 密钥泄漏封堵（8010 脱敏代理） | 部署机侧（sanitize_proxy） | 生效 |
| 4 | 模型池梯队接入（主源→备源→第二备用） | 部署机侧 opencode 配置 | 生效 |
| 5 | nginx 限流（每 IP 10r/s burst20 + 并发 10） | `gate/nginx-zrcode.conf.example` | 生效 |
| 6 | 展示页与 54 能力卡开场白 | huodouai.com/zrcode/（在线） | 生效 |
| 7 | **访客 AI 挑战门禁（方案A，2026-12-25 上线）** | `gate/` | 生效，复验全绿 |
| 8 | 桌面端/移动端接入配置包 | `clients/` | 已归档 |
| 9 | 实施记录（含两次实施修正） | `records/` | 已归档 |

## 二、门禁架构（gate/）

```
访客 ──HTTPS──▶ nginx(443)
                 ├─ access_by_lua_file(gate_check.lua) ──cosocket──▶ gate.py :8015 /check
                 │      ├─ 2xx（持有效凭证）──▶ 反代 8002（zrcode serve）
                 │      └─ 非 2xx ──▶ 302 /gate（挑战页，答对签 24h HMAC 凭证）
                 ├─ /gate ──▶ gate.py 挑战页（免门禁）
                 └─ /llms.txt /robots.txt ──▶ 保持公开（GEO 入口）
```

- `gate.py`：纯标准库门禁服务，监听 127.0.0.1:8015。/check 校验 HMAC cookie、/gate 出题、/gate/verify 答对签发 24 小时凭证；10 道题池；每 IP 10 分钟 20 次防刷。密钥从本地文件读取（600 权限），不入库。
- `gate_check.lua`：nginx Lua 校验脚本。因部署机 nginx 未编译 auth_request 模块，且 ngx.location.capture 不支持 HTTP/2 请求，改用 cosocket 直连 8015，与客户端协议无关。
- `nginx-zrcode.conf.example`：站点配置样例。三个代理 location（/、/api/、/api/(config|project)）各挂 `access_by_lua_file`；/gate 免门禁；llms.txt/robots.txt 保持公开。
- `systemd-zrcode-gate.service`：开机自启单元样例。

## 三、多端接入（clients/）

OpenCode 官方客户端（Desktop / Terminal / Mobile / Web / IDE 扩展）连接 zrcode 服务器即复用体系模型池（服务端模型梯队，客户端无需配置任何密钥）。接入步骤与凭证获取见 `clients/README.md`。

## 四、与 AgentOS 的关系

zrcode 是「OpenCode 改造线」的产品面：OpenCode 内核 + 体系能力目录（54 卡）+ 本目录归档的安全与门禁基线。AgentOS（本仓库）是自研重写线的工程底座；改造线与重写线双轨并行（宗源 2026-12-25 裁决），本目录是改造线成果在 AgentOS 仓库的整合归档位，重写线长出私有化版本后在此对齐。

## 五、边界

- 凭据、密钥、令牌一律不入库；部署机路径与内部台账编号仅作架构说明。
- 正式对外推广候宗源当次令；当前为小范围定向试用态。
