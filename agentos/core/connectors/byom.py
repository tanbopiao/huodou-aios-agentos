"""自备模型（BYOM）可选插件：默认关闭、显式开启、密钥只走环境变量。

设计边界（与内核离线口径并行不悖）：
- 默认状态 DISABLED：不读环境变量、不建网络连接、不持有任何凭据明文。
- 开启需同时满足：配置 ``enabled=true`` 且 base / model 环境变量就位；
  密钥环境变量可选（本地 Ollama 等免鉴权端点允许为空）。
- 调用走 OpenAI 兼容 ``/chat/completions`` 接口，标准库 urllib 实现，零第三方依赖。
- 内核流水线离线口径不受影响：本插件独立于 runtime 离线边界，仅显式调用时触网；
  配置域仍遵守凭据隔离（配置文件不含密钥，只有环境变量名）。
"""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional

from ...constants import CONFIG_DIR

PLUGIN_CONFIG_NAME = "model_plugin"

DEFAULT_BASE_ENV = "AGENTOS_MODEL_BASE"
DEFAULT_MODEL_ENV = "AGENTOS_MODEL_NAME"
DEFAULT_KEY_ENV = "AGENTOS_MODEL_KEY"
DEFAULT_TIMEOUT_SECONDS = 60.0


class ModelPluginDisabledError(Exception):
    """插件未启用：默认安装不依赖任何模型。"""


class ModelPluginConfigError(Exception):
    """插件已启用但环境变量未就位或取值非法。"""


class ModelPluginCallError(Exception):
    """对自备模型端点的调用失败（网络 / 协议 / 非 2xx）。"""


def load_plugin_config(config_dir=None) -> Dict[str, Any]:
    """读取插件配置；配置域只含环境变量名与开关，不含凭据。"""
    from ...core.config import load_config

    return load_config(PLUGIN_CONFIG_NAME, config_dir=config_dir)


class BYOMModelAdapter:
    """用户自备模型适配器：部署者填自己的 OpenAI 兼容端点。

    用法（三步）::

        export AGENTOS_MODEL_BASE="https://api.example.com/v1"
        export AGENTOS_MODEL_NAME="your-model"
        export AGENTOS_MODEL_KEY="sk-..."   # 可选，免鉴权端点省略

    然后在配置中将 ``enabled`` 置为 ``true``，或调用 :meth:`enable`。
    """

    protocol = "openai-chat-completions"
    default_status = "DISABLED-BY-DEFAULT"

    def __init__(
        self,
        config: Optional[Dict[str, Any]] = None,
        config_dir=None,
        env: Optional[Dict[str, str]] = None,
    ) -> None:
        self._env = env if env is not None else dict(os.environ)
        if config is None:
            config = load_plugin_config(config_dir=config_dir)
        plugin = config.get("model_plugin", {}) if isinstance(config, dict) else {}
        self.enabled = bool(plugin.get("enabled", False))
        self.base_env = str(plugin.get("base_env", DEFAULT_BASE_ENV))
        self.model_env = str(plugin.get("model_env", DEFAULT_MODEL_ENV))
        self.key_env = str(plugin.get("key_env", DEFAULT_KEY_ENV))
        self.timeout_seconds = float(plugin.get("timeout_seconds", DEFAULT_TIMEOUT_SECONDS))
        self.endpoint_ref = str(plugin.get("endpoint_ref", ""))  # 仅引用标识，不含凭据

    # ------------------------------------------------------------------
    # 状态与契约
    # ------------------------------------------------------------------
    def contract(self) -> Dict[str, Any]:
        return {
            "name": "byom_model",
            "protocol": self.protocol,
            "status": "OPT-IN-ENABLED" if self.enabled else self.default_status,
            "holds_credential": False,  # 凭据只经环境变量，不落配置、不落盘
            "network_connection": self.enabled,  # 仅显式启用后调用时触网
            "methods": ["status", "check", "chat"],
            "default_off": True,
            "core_pipeline_offline": True,
        }

    def _resolve(self) -> Dict[str, Optional[str]]:
        if not self.enabled:
            raise ModelPluginDisabledError(
                "自备模型插件默认关闭：在 config/model_plugin.json 置 enabled=true 并配置环境变量后可用。"
            )
        base = self._env.get(self.base_env, "").strip()
        model = self._env.get(self.model_env, "").strip()
        key = self._env.get(self.key_env, "").strip()
        if not base:
            raise ModelPluginConfigError(
                f"环境变量 {self.base_env} 未设置：填你的 OpenAI 兼容端点（如 https://api.example.com/v1）。"
            )
        if not model:
            raise ModelPluginConfigError(
                f"环境变量 {self.model_env} 未设置：填你的模型名。"
            )
        base = base.rstrip("/")
        if not (base.startswith("http://") or base.startswith("https://")):
            raise ModelPluginConfigError(
                f"{self.base_env} 必须以 http:// 或 https:// 开头，当前值非法。"
            )
        return {"base": base, "model": model, "key": key or None}

    # ------------------------------------------------------------------
    # 调用
    # ------------------------------------------------------------------
    def chat(
        self,
        messages: List[Dict[str, str]],
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> Dict[str, Any]:
        """发起一次对话补全；返回 {"content", "model", "latency_ms", "raw"}。"""
        resolved = self._resolve()
        url = f"{resolved['base']}/chat/completions"
        payload: Dict[str, Any] = {"model": resolved["model"], "messages": messages}
        if temperature is not None:
            payload["temperature"] = temperature
        if max_tokens is not None:
            payload["max_tokens"] = max_tokens
        headers = {"Content-Type": "application/json"}
        if resolved["key"]:
            headers["Authorization"] = f"Bearer {resolved['key']}"
        started = time.monotonic()
        try:
            req = urllib.request.Request(
                url, data=json.dumps(payload).encode("utf-8"), headers=headers, method="POST"
            )
            with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
                body = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raise ModelPluginCallError(
                f"模型端点返回 HTTP {exc.code}：检查端点地址、模型名与密钥。"
            ) from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise ModelPluginCallError(f"模型端点连接失败：{exc}") from exc
        except json.JSONDecodeError as exc:
            raise ModelPluginCallError("模型端点响应不是合法 JSON：确认端点为 OpenAI 兼容接口。") from exc
        try:
            content = body["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ModelPluginCallError("模型端点响应缺少 choices[0].message.content。") from exc
        return {
            "content": content,
            "model": body.get("model", resolved["model"]),
            "latency_ms": int((time.monotonic() - started) * 1000),
            "raw": body,
        }

    def check(self) -> Dict[str, Any]:
        """连通性自检：发一条最小问候，返回 ok 与时延。"""
        result = self.chat([{"role": "user", "content": "ping"}])
        return {
            "ok": True,
            "model": result["model"],
            "latency_ms": result["latency_ms"],
            "reply_head": result["content"][:80],
        }
