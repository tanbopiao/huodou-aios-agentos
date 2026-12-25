# zrcode 自备模型部署包（BYOM）

把 zrcode 部署到你自己的服务器上，模型用你自己的——任何 OpenAI 兼容接口都行：OpenAI、DeepSeek、智谱、通义、Kimi、本地 Ollama 等。密钥只存在你本机，不经过任何第三方。

## 三步开始用

**第 1 步：下载部署包**

```bash
git clone 本仓库后进入 products/zrcode/deploy/
# 或只下载 install.sh 一个文件也可以
```

**第 2 步：跑安装脚本（填你的模型）**

```bash
# 免交互方式（推荐，三个值换成你自己的）：
ZRCODE_BASE_URL="https://api.deepseek.com/v1" \
ZRCODE_API_KEY="sk-你的密钥" \
ZRCODE_MODEL_ID="deepseek-chat" \
bash install.sh

# 或者直接 bash install.sh，按提示逐项填写
```

**第 3 步：启动**

```bash
opencode serve --hostname 0.0.0.0 --port 4096
# 浏览器打开 http://你的服务器IP:4096 即可对话
```

## 常见问题

| 问题 | 处理 |
|------|------|
| 想换模型？ | 改 `~/.config/opencode/opencode.json` 里的 `baseURL`、`apiKey`、模型 ID，保存即生效 |
| 脚本说找不到 node？ | 先装 Node.js 18+（含 npm），或装 curl 后重跑脚本 |
| 端口被占用？ | `--port 4096` 换成其他端口 |
| 想开机自启？ | 把 `zrcode.service.example` 复制为 `/etc/systemd/system/zrcode.service`，改里面的用户名后 `systemctl enable --now zrcode` |
| 密钥安全吗？ | 密钥只写进本机配置文件，不外发；建议用限额子密钥 |

## 边界说明

- 本包只负责「连上你自己的模型」；网页门禁、限流等运营层加固按需自配（参考仓库 `products/zrcode/gate/` 的样例）。
- 实测环境：opencode 1.19.6，OpenAI 兼容流式接口验证通过（2026-12-26）。
