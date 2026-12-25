#!/usr/bin/env bash
# zrcode BYOM 一键部署脚本
# 用法：
#   交互式：bash install.sh
#   免交互：ZRCODE_BASE_URL=... ZRCODE_API_KEY=... ZRCODE_MODEL_ID=... bash install.sh
# 说明：模型由部署者自备，任何 OpenAI 兼容接口均可（OpenAI/DeepSeek/智谱/通义/本地 Ollama 等）。
set -euo pipefail

# ---------- 参数收集 ----------
prompt() { # $1=变量名 $2=提示语 $3=默认值
  local v="${!1:-}"
  if [ -z "$v" ]; then
    read -r -p "$2 [$3]: " v </dev/tty || v="$3"
    [ -z "$v" ] && v="$3"
  fi
  printf '%s' "$v"
}

BASE_URL="${ZRCODE_BASE_URL:-$(prompt ZRCODE_BASE_URL '模型接口地址(以 /v1 结尾)' 'https://api.example.com/v1')}"
API_KEY="${ZRCODE_API_KEY:-$(prompt ZRCODE_API_KEY '模型密钥' 'sk-your-key')}"
MODEL_ID="${ZRCODE_MODEL_ID:-$(prompt ZRCODE_MODEL_ID '模型ID' 'your-model-id')}"
MODEL_NAME="${ZRCODE_MODEL_NAME:-$MODEL_ID}"
PROVIDER_ID="${ZRCODE_PROVIDER_ID:-mymodel}"

# ---------- 安装内核 ----------
if ! command -v opencode >/dev/null 2>&1; then
  echo "[1/3] 安装 opencode 内核..."
  if command -v npm >/dev/null 2>&1; then
    npm install -g opencode-ai
  elif command -v curl >/dev/null 2>&1; then
    curl -fsSL https://opencode.ai/install | bash
  else
    echo "错误：请先安装 Node.js(含npm) 或 curl，再重跑本脚本" >&2
    exit 1
  fi
else
  echo "[1/3] opencode 内核已安装：$(opencode --version 2>/dev/null || echo '未知版本')"
fi

# ---------- 生成配置 ----------
echo "[2/3] 生成模型配置（模型由你自备，密钥只存在本机）..."
CONF_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/opencode"
mkdir -p "$CONF_DIR"
if [ -f "$CONF_DIR/opencode.json" ]; then
  cp "$CONF_DIR/opencode.json" "$CONF_DIR/opencode.json.bak-$(date +%Y%m%d%H%M%S)"
  echo "  已备份原配置"
fi
cat > "$CONF_DIR/opencode.json" <<EOF
{
  "\$schema": "https://opencode.ai/config.json",
  "provider": {
    "$PROVIDER_ID": {
      "npm": "@ai-sdk/openai-compatible",
      "name": "$MODEL_NAME",
      "options": {
        "baseURL": "$BASE_URL",
        "apiKey": "$API_KEY"
      },
      "models": {
        "$MODEL_ID": { "name": "$MODEL_NAME" }
      }
    }
  },
  "model": "$PROVIDER_ID/$MODEL_ID"
}
EOF

# ---------- 完成 ----------
echo "[3/3] 部署完成！"
echo
echo "  启动网页服务： opencode serve --hostname 0.0.0.0 --port 4096"
echo "  命令行对话：   opencode run \"你好\""
echo "  配置位置：     $CONF_DIR/opencode.json（换模型改这里即可）"
echo
echo "  可选：把 zrcode.service.example 复制为 /etc/systemd/system/zrcode.service"
echo "  并按需修改后执行 systemctl enable --now zrcode，实现开机自启。"
