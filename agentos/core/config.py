"""配置加载与配置 / 凭据隔离。

- 业务配置从 ``config/*.json`` 读取；凭据不属于配置域，凭据访问走 ``security.credentials``。
- 加载时拒绝已知敏感键名（如 api_key / token / secret / password / private_key），
  保证样例配置不含明文敏感值。
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from ..constants import CONFIG_DIR

# 敏感键名模式（仅做键名拦截；样例配置命中即报错）
# 仅拦截直接承载秘密材料的键；凭据策略元数据小节（credential_policy）允许保留。
_SENSITIVE_KEY_PATTERN = re.compile(
    r"(api[_-]?key|access[_-]?token|refresh[_-]?token|secret|password|passwd|private[_-]?key|auth[_-]?token)",
    re.IGNORECASE,
)


class ConfigError(Exception):
    pass


def _find_sensitive_keys(obj: Any, path: str = "") -> List[str]:
    found: List[str] = []
    if isinstance(obj, dict):
        for key, value in obj.items():
            key_path = f"{path}.{key}" if path else str(key)
            if _SENSITIVE_KEY_PATTERN.search(str(key)):
                found.append(key_path)
            found.extend(_find_sensitive_keys(value, key_path))
    elif isinstance(obj, list):
        for idx, value in enumerate(obj):
            found.extend(_find_sensitive_keys(value, f"{path}[{idx}]"))
    return found


def load_config(name: str, config_dir: Optional[Path] = None) -> Dict[str, Any]:
    base = Path(config_dir) if config_dir else CONFIG_DIR
    path = base / f"{name}.json"
    if not path.exists():
        raise ConfigError(f"配置文件不存在: {path}")
    with open(path, "r", encoding="utf-8") as fh:
        cfg = json.load(fh)
    sensitive = _find_sensitive_keys(cfg)
    if sensitive:
        raise ConfigError(f"配置文件包含敏感键（凭据不得写入配置域）: {sensitive}")
    return cfg


def config_isolated_from_credentials(config: Dict[str, Any]) -> bool:
    """配置域与凭据域分离判定：不含敏感键且不含疑似凭据值。"""
    if _find_sensitive_keys(config):
        return False
    for value in _iter_leaves(config):
        if isinstance(value, str) and _looks_like_secret(value):
            return False
    return True


def assert_offline_config(config: Dict[str, Any]) -> None:
    """离线口径断言：骨架配置不得开启网络访问；违反即抛 ConfigError。"""
    runtime = config.get("runtime", {}) if isinstance(config, dict) else {}
    if not isinstance(runtime, dict):
        raise ConfigError("runtime 配置段必须为对象")
    if runtime.get("network_access") is True:
        raise ConfigError("本地骨架离线口径：禁止开启 network_access")
    if runtime.get("offline") is False:
        raise ConfigError("本地骨架离线口径：不得关闭 offline 标志")


def runtime_mode(config: Dict[str, Any]) -> str:
    runtime = config.get("runtime", {}) if isinstance(config, dict) else {}
    return str(runtime.get("mode", "light"))


def _iter_leaves(obj: Any):
    if isinstance(obj, dict):
        for v in obj.values():
            yield from _iter_leaves(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _iter_leaves(v)
    else:
        yield obj


def _looks_like_secret(value: str) -> bool:
    if len(value) < 16:
        return False
    # 高熵 / 常见 token 前缀
    prefixes = ("sk-", "ghp_", "gho_", "xox", "AKIA", "Bearer ")
    return any(value.startswith(p) for p in prefixes) or bool(
        re.search(r"[A-Za-z0-9]{24,}", value)
    )
