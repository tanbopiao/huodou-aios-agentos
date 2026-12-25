# 自备模型（BYOM）可选插件

> 默认关闭 · 密钥只走环境变量 · 内核离线口径不变

AgentOS 默认安装**不依赖任何模型**：内核流水线完全离线（`offline=true`、`network_access=false`），不触网、不调用付费模型。需要接大模型能力时，用本插件填**你自己的** OpenAI 兼容端点——OpenAI、DeepSeek、智谱、通义、Kimi、本地 Ollama / vLLM 等均适用。

## 三步启用

1. **设环境变量**（密钥只经环境变量，不写入任何配置文件）：

   ```bash
   export AGENTOS_MODEL_BASE="https://api.example.com/v1"   # 你的 OpenAI 兼容端点
   export AGENTOS_MODEL_NAME="your-model"                   # 你的模型名
   export AGENTOS_MODEL_KEY="sk-..."                        # 可选；免鉴权端点（如本地 Ollama）省略
   ```

2. **开启插件**：把 `config/model_plugin.json` 中的 `enabled` 置为 `true`。

3. **自检**：

   ```bash
   agentos model status   # 查看契约与启用状态（离线，不触网）
   agentos model check    # 对你的端点发一条最小问候，验证连通（显式触网）
   ```

## 代码调用

```python
from agentos.core.connectors.byom import BYOMModelAdapter

adapter = BYOMModelAdapter()
result = adapter.chat([{"role": "user", "content": "你好"}])
print(result["content"])   # 模型回复
print(result["latency_ms"])
```

## 边界与纪律

- **默认关闭**：未启用时插件不读环境、不建连接、不持有凭据；`agentos model status` 显示 `DISABLED-BY-DEFAULT`。
- **配置域零凭据**：配置文件只含环境变量**名**与开关，加载器会拒绝任何敏感键；密钥明文只存在于你自己的环境变量里。
- **内核离线不变**：插件独立于内核流水线的离线边界，仅显式调用 `chat` / `check` 时触网；内核 `run` / `meta-loop` 等命令行为不变。
- **标准库实现**：零第三方依赖，标准库 `urllib` 直连 OpenAI 兼容 `/chat/completions`。
- **托管模型池是省事选项，不是前提**：自有部署默认走 BYOM；托管版模型池仅作为可选便利配置保留。
