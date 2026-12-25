"""运行时预算闸门与完成判定器。

运行时保留执行权与终止权：模型只能提交工具意图、产物清单和完成自述；
预算扣减、工具准入、产物大小限制和最终完成状态由本模块独立判定。
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, Optional, Sequence, Tuple


@dataclass(frozen=True)
class BudgetConfig:
    """本地运行时预算口径。"""

    max_rounds: int = 12
    timeout_seconds: float = 180.0
    max_output_bytes: int = 65_536
    max_artifact_bytes: int = 10_485_760
    allowed_tools: Tuple[str, ...] = ()

    @classmethod
    def from_config(cls, config: Optional[Dict[str, Any]]) -> "BudgetConfig":
        runtime = dict((config or {}).get("runtime") or {})
        allowed = runtime.get("allowed_tools") or ()
        return cls(
            max_rounds=int(runtime.get("max_rounds", cls.max_rounds)),
            timeout_seconds=float(runtime.get("timeout_seconds", cls.timeout_seconds)),
            max_output_bytes=int(runtime.get("max_output_bytes", cls.max_output_bytes)),
            max_artifact_bytes=int(
                runtime.get("max_artifact_bytes", cls.max_artifact_bytes)
            ),
            allowed_tools=tuple(str(tool) for tool in allowed),
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "max_rounds": self.max_rounds,
            "timeout_seconds": self.timeout_seconds,
            "max_output_bytes": self.max_output_bytes,
            "max_artifact_bytes": self.max_artifact_bytes,
            "allowed_tools": list(self.allowed_tools),
        }

    @classmethod
    def from_dict(cls, raw: Dict[str, Any]) -> "BudgetConfig":
        return cls(
            max_rounds=int(raw.get("max_rounds", cls.max_rounds)),
            timeout_seconds=float(raw.get("timeout_seconds", cls.timeout_seconds)),
            max_output_bytes=int(raw.get("max_output_bytes", cls.max_output_bytes)),
            max_artifact_bytes=int(
                raw.get("max_artifact_bytes", cls.max_artifact_bytes)
            ),
            allowed_tools=tuple(str(tool) for tool in raw.get("allowed_tools") or ()),
        )

    def validate(self) -> None:
        if self.max_rounds <= 0:
            raise ValueError("max_rounds must be positive")
        if self.timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")
        if self.max_output_bytes <= 0 or self.max_artifact_bytes <= 0:
            raise ValueError("byte limits must be positive")
        if any(not str(tool).strip() for tool in self.allowed_tools):
            raise ValueError("allowed_tools entries must be non-empty strings")


@dataclass(frozen=True)
class BudgetVerdict:
    """单次预算或工具准入判定。"""

    allowed: bool
    reason: str
    remaining: Dict[str, Any] = field(default_factory=dict)


class RuntimeBudget:
    """记录轮次、耗时、输出与产物字节预算；超限后停止并保留原因。"""

    def __init__(
        self,
        config: Optional[BudgetConfig] = None,
        clock: Optional[Callable[[], float]] = None,
    ) -> None:
        self.config = config or BudgetConfig()
        self.config.validate()
        self._clock = clock or time.monotonic
        self._started_at = self._clock()
        self.restored = False
        self.rounds = 0
        self.output_bytes = 0
        self.artifact_bytes = 0
        self.stopped = False
        self.stop_reason: Optional[str] = None

    def _stop(self, reason: str) -> None:
        self.stopped = True
        self.stop_reason = reason

    @property
    def elapsed_seconds(self) -> float:
        return max(0.0, self._clock() - self._started_at)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "schema_version": 1,
            "restored": self.restored,
            "config": self.config.to_dict(),
            "stopped": self.stopped,
            "stop_reason": self.stop_reason,
            "rounds": self.rounds,
            "output_bytes": self.output_bytes,
            "artifact_bytes": self.artifact_bytes,
            "elapsed_seconds": round(self.elapsed_seconds, 6),
        }

    @classmethod
    def from_dict(
        cls, raw: Dict[str, Any], clock: Optional[Callable[[], float]] = None
    ) -> "RuntimeBudget":
        config = BudgetConfig.from_dict(raw.get("config") or {})
        budget = cls(config=config, clock=clock)
        elapsed = float(raw.get("elapsed_seconds", 0.0))
        budget._started_at = budget._clock() - elapsed
        budget.restored = True
        budget.stopped = bool(raw.get("stopped", False))
        budget.stop_reason = raw.get("stop_reason")
        budget.rounds = int(raw.get("rounds", 0))
        budget.output_bytes = int(raw.get("output_bytes", 0))
        budget.artifact_bytes = int(raw.get("artifact_bytes", 0))
        return budget

    def tool_verdict(self, tool: str) -> BudgetVerdict:
        if self.stopped:
            return BudgetVerdict(False, "RUNTIME_STOPPED", self.status())
        if self.config.allowed_tools and tool not in self.config.allowed_tools:
            self._stop("TOOL_NOT_ALLOWED")
            return BudgetVerdict(False, self.stop_reason, self.status())
        return BudgetVerdict(True, "TOOL_ALLOWED", self.status())

    def reserve_round(self) -> BudgetVerdict:
        if self.stopped:
            return BudgetVerdict(False, "RUNTIME_STOPPED", self.status())
        if self.rounds >= self.config.max_rounds:
            self._stop("BUDGET_ROUNDS_EXHAUSTED")
            return BudgetVerdict(False, self.stop_reason, self.status())
        self.rounds += 1
        return BudgetVerdict(True, "ROUND_RESERVED", self.status())

    def record_output(self, size: int) -> BudgetVerdict:
        if size < 0:
            raise ValueError("output size must be non-negative")
        if self.stopped:
            return BudgetVerdict(False, "RUNTIME_STOPPED", self.status())
        if self.output_bytes + size > self.config.max_output_bytes:
            self._stop("OUTPUT_BYTES_EXHAUSTED")
            return BudgetVerdict(False, self.stop_reason, self.status())
        self.output_bytes += size
        return BudgetVerdict(True, "OUTPUT_RECORDED", self.status())

    def record_artifact(self, size: int) -> BudgetVerdict:
        if size < 0:
            raise ValueError("artifact size must be non-negative")
        if self.stopped:
            return BudgetVerdict(False, "RUNTIME_STOPPED", self.status())
        if self.artifact_bytes + size > self.config.max_artifact_bytes:
            self._stop("ARTIFACT_BYTES_EXHAUSTED")
            return BudgetVerdict(False, self.stop_reason, self.status())
        self.artifact_bytes += size
        return BudgetVerdict(True, "ARTIFACT_RECORDED", self.status())

    def check_timeout(self) -> BudgetVerdict:
        if self.stopped:
            return BudgetVerdict(False, "RUNTIME_STOPPED", self.status())
        if self.elapsed_seconds > self.config.timeout_seconds:
            self._stop("TIMEOUT")
            return BudgetVerdict(False, self.stop_reason, self.status())
        return BudgetVerdict(True, "WITHIN_TIMEOUT", self.status())

    def status(self) -> Dict[str, Any]:
        return {
            "restored": self.restored,
            "stopped": self.stopped,
            "stop_reason": self.stop_reason,
            "rounds": self.rounds,
            "max_rounds": self.config.max_rounds,
            "elapsed_seconds": round(self.elapsed_seconds, 6),
            "timeout_seconds": self.config.timeout_seconds,
            "output_bytes": self.output_bytes,
            "max_output_bytes": self.config.max_output_bytes,
            "artifact_bytes": self.artifact_bytes,
            "max_artifact_bytes": self.config.max_artifact_bytes,
        }


@dataclass(frozen=True)
class CompletionVerdict:
    """完成验收结果；模型自述不参与通过判定。"""

    state: str
    missing: Tuple[str, ...]
    blockers: Tuple[str, ...]
    reason: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "state": self.state,
            "missing": list(self.missing),
            "blockers": list(self.blockers),
            "reason": self.reason,
        }


class CompletionJudge:
    """按产物、证据、测试、配置和阻塞清单独立判定任务是否完成。"""

    def evaluate(
        self,
        *,
        artifacts: Sequence[Any],
        evidence: Sequence[Any] | Dict[str, Any],
        blockers: Sequence[str],
        tests_green: bool,
        config_valid: bool,
        model_self_completed: bool = False,
    ) -> CompletionVerdict:
        missing: list[str] = []
        if not artifacts:
            missing.append("required_artifacts_present")
        if not evidence:
            missing.append("evidence_hashes_bound")
        if not tests_green:
            missing.append("tests_green")
        if not config_valid:
            missing.append("config_schema_valid")
        if blockers is None:
            missing.append("blockers_listed")

        blocker_list = tuple(str(item) for item in blockers or [])
        state = "COMPLETED" if not missing else "BLOCKED"
        reason = (
            "completion checklist satisfied"
            if state == "COMPLETED"
            else "missing completion evidence: " + ", ".join(missing)
        )
        if model_self_completed:
            reason += "; model completion claim was not used as approval"
        return CompletionVerdict(state, tuple(missing), blocker_list, reason)
