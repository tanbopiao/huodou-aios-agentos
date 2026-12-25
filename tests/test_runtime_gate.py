"""运行时预算闸门与完成判定器测试。"""

from agentos.core.config import load_config
from agentos.core.runtime_gate import (
    BudgetConfig,
    CompletionJudge,
    RuntimeBudget,
)


class _Clock:
    def __init__(self) -> None:
        self.value = 0.0

    def __call__(self) -> float:
        return self.value


def _budget(**overrides) -> RuntimeBudget:
    config = BudgetConfig(
        max_rounds=2,
        timeout_seconds=5.0,
        max_output_bytes=10,
        max_artifact_bytes=10,
        allowed_tools=("tool_a",),
        **overrides,
    )
    return RuntimeBudget(config=config, clock=_Clock())


def test_tool_whitelist_blocks_unlisted_tool_and_stops_runtime():
    budget = _budget()
    allowed = budget.tool_verdict("tool_a")
    assert allowed.allowed is True

    rejected = budget.tool_verdict("tool_b")
    assert rejected.allowed is False
    assert rejected.reason == "TOOL_NOT_ALLOWED"
    assert budget.stopped is True
    assert budget.reserve_round().allowed is False


def test_round_budget_stops_after_max_rounds():
    budget = _budget()
    assert budget.reserve_round().allowed is True
    assert budget.reserve_round().allowed is True
    verdict = budget.reserve_round()
    assert verdict.allowed is False
    assert verdict.reason == "BUDGET_ROUNDS_EXHAUSTED"


def test_output_and_artifact_byte_limits_stop_runtime():
    output_budget = _budget()
    assert output_budget.record_output(6).allowed is True
    assert output_budget.record_output(5).allowed is False
    assert output_budget.stop_reason == "OUTPUT_BYTES_EXHAUSTED"

    artifact_budget = _budget()
    assert artifact_budget.record_artifact(8).allowed is True
    assert artifact_budget.record_artifact(3).allowed is False
    assert artifact_budget.stop_reason == "ARTIFACT_BYTES_EXHAUSTED"


def test_timeout_verdict_uses_injected_clock():
    budget = _budget()
    budget._clock.value = 6.0
    verdict = budget.check_timeout()
    assert verdict.allowed is False
    assert verdict.reason == "TIMEOUT"
    assert budget.status()["elapsed_seconds"] == 6.0


def test_completion_judge_ignores_model_self_completed_claim():
    verdict = CompletionJudge().evaluate(
        artifacts=[{"key": "manifest"}],
        evidence={"sha256": "local-evidence"},
        blockers=[],
        tests_green=True,
        config_valid=True,
        model_self_completed=True,
    )
    assert verdict.state == "COMPLETED"
    assert verdict.missing == ()
    assert "model completion claim was not used as approval" in verdict.reason


def test_completion_judge_lists_missing_evidence_and_blocker_registry():
    verdict = CompletionJudge().evaluate(
        artifacts=[],
        evidence={},
        blockers=None,
        tests_green=False,
        config_valid=False,
    )
    assert verdict.state == "BLOCKED"
    assert set(verdict.missing) == {
        "required_artifacts_present",
        "evidence_hashes_bound",
        "tests_green",
        "config_schema_valid",
        "blockers_listed",
    }


def test_budget_config_reads_agentos_runtime_section():
    config = load_config("agentos")
    budget_config = BudgetConfig.from_config(config)
    assert budget_config.max_rounds == 12
    assert budget_config.timeout_seconds == 180.0
    assert budget_config.max_output_bytes == 65_536
    assert budget_config.max_artifact_bytes == 10_485_760
