# 实施记录：方案A 新建访客门禁（2026-12-25，已上线）

> 脱敏归档版。原文见内部事项台账；本版去除内部台账编号与部署机敏感路径细节，保留架构与复验事实。

## 一、背景

zrcode 访客入口（独立域名）此前无门禁直达应用端口，主站侧原设想的门禁经实机核验不存在（前提失配，已停手留档）。宗源 2026-12-25 拍板方案A：在访客入口前新建轻量 AI 挑战门禁。

## 二、实施内容

| 组件 | 说明 |
|---|---|
| 门禁服务 | 纯标准库 Python，监听 127.0.0.1:8015；/check 校验 HMAC cookie、/gate 挑战页、/gate/verify 答对签发 24h 凭证；10 道题池；每 IP 10 分钟 20 次防刷；systemd 开机自启 |
| 密钥 | 部署机本地文件（600 权限），openssl rand -hex 32 生成，不入库 |
| 校验脚本 | nginx Lua 脚本，cosocket 直连 8015 /check，2xx 放行，否则 302 挑战页 |
| nginx 配置 | 三个代理 location（/、/api/、/api/(config|project)）各挂 access_by_lua_file；/gate 免门禁；llms.txt/robots.txt 保持公开；原配置先备份再覆盖，覆盖后恢复不可变属性保护 |

## 三、实施中的两次修正（留痕）

1. **auth_request 不可用**：部署机 nginx 1.30.2 未编译 http_auth_request_module，`nginx -t` 报 unknown directive。改用部署机已有的 lua_nginx_module 实现。
2. **ngx.location.capture 不支持 HTTP/2**：首版 Lua 用 capture 发内部子请求，HTTP/2 访问报「http2 requests not supported yet」返回 500。改为 cosocket 直连 8015，与客户端协议无关，复验通过。

## 四、公网复验（2026-12-25，全绿）

| 复验项 | 结果 |
|---|---|
| 无凭证访问 `/` 与 `/api/config` | 302 → /gate（拦截生效） |
| /gate 挑战页 | 200 出题 |
| 答对 | 302 回首页 + Set-Cookie（HttpOnly/SameSite=Lax/24h） |
| 带凭证访问 `/` 与 `/api/config` | 200（放行生效） |
| llms.txt / robots.txt | 200 保持公开 |
| 主站与主站控制台路径 | 200 不受影响 |

## 五、遗留与候办

- 模型源接续：主源免费额度 2026-12-30 到期，12-29 复测、12-30 当日切第二源（失败用兜底源），已列入接管班次指令。
- 密钥轮换：宗源本人操作，建议正式对外推广前完成。
- 正式对外推广：候宗源当次令；当前为小范围定向试用态。
