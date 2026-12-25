"""CLI 冒烟测试：validate / registry list / health 子命令可运行，health 输出合法 JSON。"""

import json

from agentos import cli


def test_cli_validate_exit_zero(capsys):
    assert cli.main(["validate"]) == 0
    out = capsys.readouterr().out
    assert json.loads(out)["ok"] is True


def test_cli_registry_list(capsys):
    assert cli.main(["registry", "list"]) == 0
    out = capsys.readouterr().out
    assert "op01_p4_truth_reconcile" in out
    assert "op27_keyframe_9x16_consistency" in out


def test_cli_health_valid_json(capsys):
    assert cli.main(["health"]) == 0
    out = capsys.readouterr().out
    health = json.loads(out)
    assert health["ok"] is True
    assert health["registry"]["operator_count"] == 27
    assert health["operators"]["1"]["status"] == "ACTIVE-LOCAL"


def test_cli_status_alias(capsys):
    assert cli.main(["status"]) == 0
    health = json.loads(capsys.readouterr().out)
    assert health["audit"]["chain_height"] >= 0


def test_cli_meta_loop_valid_json(capsys):
    assert cli.main(["meta-loop", "--tests-green"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["closed_loop"] is True
    assert len(result["stages"]) == 9
    assert result["state"]["registry_check"]["registry_ok"] is True


def test_cli_repair_round_valid_json(capsys):
    assert cli.main(["repair-round"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["schema"] == "AGENTOS-REPAIR-ROUND-V1"
    assert result["boundary"]["offline"] is True
    assert result["boundary"]["business_operator_delta"] == 0
