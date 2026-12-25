"""自备模型（BYOM）插件测试：默认关闭契约、环境变量解析、本地模拟端点端到端。

不依赖任何外部网络：模拟端点用标准库 http.server 在本机随机端口起线程。
"""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from agentos.core.config import load_config
from agentos.core.connectors.byom import (
    BYOMModelAdapter,
    ModelPluginCallError,
    ModelPluginConfigError,
    ModelPluginDisabledError,
)


# ---------------------------------------------------------------------------
# 模拟 OpenAI 兼容端点
# ---------------------------------------------------------------------------
class _MockOpenAIHandler(BaseHTTPRequestHandler):
    def do_POST(self):  # noqa: N802
        if self.path != "/v1/chat/completions":
            self.send_response(404)
            self.end_headers()
            return
        length = int(self.headers.get("Content-Length", "0"))
        payload = json.loads(self.rfile.read(length).decode("utf-8"))
        auth = self.headers.get("Authorization", "")
        body = json.dumps(
            {
                "model": payload.get("model", "mock-model"),
                "choices": [
                    {
                        "index": 0,
                        "message": {
                            "role": "assistant",
                            "content": f"mock-reply:{payload['messages'][-1]['content']}:auth={'yes' if auth else 'no'}",
                        },
                        "finish_reason": "stop",
                    }
                ],
            }
        ).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):  # 静默访问日志
        return


@pytest.fixture()
def mock_endpoint():
    server = ThreadingHTTPServer(("127.0.0.1", 0), _MockOpenAIHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_port}/v1"
    server.shutdown()


# ---------------------------------------------------------------------------
# 默认关闭契约
# ---------------------------------------------------------------------------
def test_default_config_is_disabled_and_offline():
    cfg = load_config("model_plugin")
    adapter = BYOMModelAdapter(config=cfg, env={})
    contract = adapter.contract()
    assert contract["status"] == "DISABLED-BY-DEFAULT"
    assert contract["default_off"] is True
    assert contract["network_connection"] is False
    assert contract["holds_credential"] is False
    assert contract["core_pipeline_offline"] is True


def test_disabled_chat_raises_without_touching_env():
    adapter = BYOMModelAdapter(env={})
    with pytest.raises(ModelPluginDisabledError):
        adapter.chat([{"role": "user", "content": "hi"}])


def test_config_domain_has_no_credential_values():
    cfg = load_config("model_plugin")
    text = json.dumps(cfg, ensure_ascii=False)
    assert "sk-" not in text
    assert "Bearer" not in text


# ---------------------------------------------------------------------------
# 启用后：环境变量解析与调用
# ---------------------------------------------------------------------------
def _enabled_adapter(mock_endpoint, env_overrides=None):
    cfg = load_config("model_plugin")
    cfg["model_plugin"]["enabled"] = True
    env = {"AGENTOS_MODEL_BASE": mock_endpoint, "AGENTOS_MODEL_NAME": "mock-model"}
    env.update(env_overrides or {})
    return BYOMModelAdapter(config=cfg, env=env)


def test_enabled_without_base_env_raises_config_error(mock_endpoint):
    cfg = load_config("model_plugin")
    cfg["model_plugin"]["enabled"] = True
    adapter = BYOMModelAdapter(config=cfg, env={})
    with pytest.raises(ModelPluginConfigError):
        adapter.chat([{"role": "user", "content": "hi"}])


def test_enabled_with_invalid_base_scheme_raises(mock_endpoint):
    adapter = _enabled_adapter(mock_endpoint, {"AGENTOS_MODEL_BASE": "ftp://not-http"})
    with pytest.raises(ModelPluginConfigError):
        adapter.chat([{"role": "user", "content": "hi"}])


def test_chat_end_to_end_with_mock_endpoint(mock_endpoint):
    adapter = _enabled_adapter(mock_endpoint)
    result = adapter.chat([{"role": "user", "content": "ping"}])
    assert result["content"] == "mock-reply:ping:auth=no"
    assert result["model"] == "mock-model"
    assert result["latency_ms"] >= 0
    contract = adapter.contract()
    assert contract["status"] == "OPT-IN-ENABLED"
    assert contract["network_connection"] is True


def test_check_reports_ok(mock_endpoint):
    adapter = _enabled_adapter(mock_endpoint, {"AGENTOS_MODEL_KEY": "sk-test-not-a-real-key"})
    check = adapter.check()
    assert check["ok"] is True
    assert check["model"] == "mock-model"
    assert check["reply_head"].startswith("mock-reply:ping")


def test_call_error_on_bad_endpoint():
    cfg = load_config("model_plugin")
    cfg["model_plugin"]["enabled"] = True
    adapter = BYOMModelAdapter(
        config=cfg,
        env={
            "AGENTOS_MODEL_BASE": "http://127.0.0.1:1/v1",  # 不可达端口
            "AGENTOS_MODEL_NAME": "x",
        },
    )
    with pytest.raises(ModelPluginCallError):
        adapter.chat([{"role": "user", "content": "hi"}])
