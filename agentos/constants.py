"""品牌 / DID / 节点 / 锚点、状态枚举、阈值常量。

品牌字段与 registry_seed/operators_27.json 的 brand 块保持一致；
本模块提供代码内枚举与阈值镜像，seed JSON 仍是算子台账的唯一事实源。
"""

from __future__ import annotations

from enum import Enum
from pathlib import Path

# ---------------------------------------------------------------------------
# 项目路径
# ---------------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parent.parent
SEED_PATH = PROJECT_ROOT / "registry_seed" / "operators_27.json"
CONFIG_DIR = PROJECT_ROOT / "config"
DATA_DIR = PROJECT_ROOT / "data"
FIXTURE_DIR = PROJECT_ROOT / "dataset" / "fixtures"

# ---------------------------------------------------------------------------
# 品牌常量（镜像 seed brand 块，禁止在业务代码里二次硬编码品牌名）
# ---------------------------------------------------------------------------
BRAND_DISPLAY_NAME = "火斗云智AIOS"
BRAND_DISPLAY_NAME_EN = "Huodou Cloud AIOS"
INTERNAL_COMPONENT = "ZONGYUAN-ROOT"
DID = "DID-BR-000002"
NODE_ID = "ZR-NODE-DC2E51C0"
ANCHOR = "Ω₀⊂⊙∞⊂Ω"

# ---------------------------------------------------------------------------
# 状态三分法 + 授权待就位状态
# ---------------------------------------------------------------------------


class OperatorStatus(str, Enum):
    ACTIVE_LOCAL = "ACTIVE-LOCAL"
    PREACTIVE = "PREACTIVE"
    PARKED_NONBLOCKING = "PARKED-NONBLOCKING"
    PENDING_AUTHORIZATION = "PENDING-AUTHORIZATION"


VALID_STATUSES = {s.value for s in OperatorStatus}
BLOCKING_STATUSES = {
    OperatorStatus.PARKED_NONBLOCKING.value,
    OperatorStatus.PREACTIVE.value,
    OperatorStatus.PENDING_AUTHORIZATION.value,
}

# ---------------------------------------------------------------------------
# 运行模式
# ---------------------------------------------------------------------------
DEFAULT_MODE = "light"
VALID_MODES = {"light", "deep"}

# ---------------------------------------------------------------------------
# 漂移分级阈值（与 seed op06 一致：黄 >5 / 橙 >10 / 红 >20，单位 %）
# ---------------------------------------------------------------------------
DRIFT_THRESHOLDS = {"yellow": 5.0, "orange": 10.0, "red": 20.0}

# 十层层序
LAYER_ORDER = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]

# 算子数量（拓扑完整性断言用；真值以 seed JSON 运行时加载为准）
EXPECTED_OPERATOR_COUNT = 27

# 凭据约束：仅保留指纹与末四位，禁止原文回显/落盘
CREDENTIAL_MASK = "****"
CREDENTIAL_TAIL_LENGTH = 4

# 合成数据标注前缀（示例 / 夹具中的虚构数据必须可识别）
SYNTHETIC_MARKER = "[SYNTHETIC-FICTIONAL]"
