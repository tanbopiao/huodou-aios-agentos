"""配置隔离：配置域与凭据域分离；样例配置无敏感键。"""

import json

import pytest

from agentos.core.config import (
    config_isolated_from_credentials,
    load_config,
    ConfigError,
)
from agentos.constants import CONFIG_DIR


def test_sample_configs_load_and_isolated():
    for name in ("agentos", "security"):
        cfg = load_config(name, CONFIG_DIR)
        assert config_isolated_from_credentials(cfg) is True


def test_config_has_no_sensitive_keys(tmp_path):
    cfg = {"runtime": {"mode": "light"}, "credential_policy": {"label": "600"}}
    assert config_isolated_from_credentials(cfg) is True


def test_sensitive_key_rejected(tmp_path):
    bad = {"api_key": "should-not-appear", "runtime": {"mode": "light"}}
    (tmp_path / "bad.json").write_text(json.dumps(bad), encoding="utf-8")
    with pytest.raises(ConfigError):
        load_config("bad", tmp_path)


def test_secret_like_value_rejected_by_isolation():
    cfg = {"token": "sk-abcdefghijklmnopqrstuvwxyz123456"}
    assert config_isolated_from_credentials(cfg) is False
