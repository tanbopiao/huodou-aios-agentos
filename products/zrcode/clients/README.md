# OpenCode 多端接入 zrcode 服务器配置包

> 归档日期：2026-12-25 ｜ 适用：OpenCode Desktop（macOS/Windows/Linux）、Terminal、Mobile、Web、IDE 扩展（VS Code/Cursor/Zed/Windsurf/VSCodium）

OpenCode 官方客户端连接 zrcode 服务器后，模型由服务端统一供给（体系模型池梯队：主源→备源→第二备用，服务端切换，客户端零密钥配置）。客户端要做的只有两件事：连上服务器、过一次门禁。

## 一、连接信息

- 服务器地址（公网）：`https://zrcode.huodouai.com`
- 门禁：访客 AI 挑战页，答对一题即发 24 小时访问凭证（HttpOnly cookie `zr_gate`）。
- 公开入口：`/llms.txt`、`/robots.txt` 无需凭证。

## 二、接入步骤

### 1. 获取访问凭证（每 24 小时一次）

1. 浏览器打开 `https://zrcode.huodouai.com`，会被引导到挑战页；
2. 答对页面上的小题，自动发凭证并进入产品面；
3. 如需在桌面/移动客户端使用：打开浏览器开发者工具 → Application/存储 → Cookies，复制 `zr_gate` 的值（形如 `<时间戳>.<签名>`）。

### 2. 客户端配置

OpenCode 客户端连接远端服务器时，在请求头带上凭证：

```
Cookie: zr_gate=<复制的值>
```

- **Desktop / IDE 扩展**：在连接远端 server 的设置中填入服务器地址，并在自定义请求头中加 `Cookie: zr_gate=<值>`（客户端支持自定义 header 时）。
- **Terminal**：`opencode` 直连本机 `zrcode serve` 场景无需凭证（本机回环）；跨机连接时同上带 Cookie 头。
- **Mobile / Web**：直接浏览器访问 `https://zrcode.huodouai.com`，过门禁即用，无需额外配置。

### 3. 模型说明

- 客户端不配置任何模型密钥；模型梯队由服务端 `opencode.json` 统一管理（主源到期自动按梯队切换，配置先备份再切换）。
- 访客侧工具权限受服务端 permission 白名单约束（bash/edit/execute 禁用，仅白名单放行），客户端无需额外设置。

## 三、常见问题

| 现象 | 处理 |
|------|------|
| 访问被跳到挑战页 | 凭证缺失或过期（24 小时），重新答一次题即可 |
| API 请求 302 | 请求头未带 `Cookie: zr_gate=...`，按第二节补上 |
| 答题提示过于频繁 | 每 IP 10 分钟内最多 20 次尝试，稍后再试 |
| 模型无响应 | 服务端模型梯队切换窗口（见服务端记录），稍候重试 |

## 四、边界

- 凭证与个人会话数据仅存本机/浏览器，不入库不上报。
- 本配置包为脱敏归档版；部署机内部路径、密钥文件位置不在公开范围。
