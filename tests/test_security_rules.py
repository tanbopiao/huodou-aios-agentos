"""安全规则：熔断隔离、角色隔离、漂移分级、凭据零回显。"""

import pytest

from agentos.security.efuse import EfuseController
from agentos.security.role_isolation import check_isolation
from agentos.security.drift_gate import classify, gate
from agentos.security import credentials
from agentos.security.credentials import register, assert_no_secret, CredentialPolicyError


# -- 熔断 -------------------------------------------------------------------


def test_efuse_fuses_branch_and_blocks_main_chain():
    controller = EfuseController(threshold=1)
    fused = controller.evaluate("BR1", ["rule_mismatch", "unauthorized_write"])
    assert fused.isolated is True
    assert controller.write_to_main_chain("BR1", "record") is False
    assert controller.main_chain_intact is True


def test_efuse_keeps_clean_branch_connected():
    controller = EfuseController(threshold=1)
    clean = controller.evaluate("BR2", [])
    assert clean.isolated is False
    assert controller.write_to_main_chain("BR2", "record") is True


# -- 角色隔离 ---------------------------------------------------------------


def test_role_isolation_detects_cross_domain_leak():
    report = check_isolation(
        [{"agent_id": "A1", "rules": ["truth:ok", "finance:secret_rule"]}],
        {"A1": ["truth"]},
    )
    assert report.isolated is False
    assert len(report.cross_domain_leaks) == 1


def test_role_isolation_clean_when_domains_match():
    report = check_isolation(
        [{"agent_id": "A1", "rules": ["truth:ok", "audit:append"]}],
        {"A1": ["truth", "audit"]},
    )
    assert report.isolated is True


# -- 漂移分级 ---------------------------------------------------------------


def test_drift_level_boundaries():
    assert classify(3.0).level == "blue"
    assert classify(6.0).level == "yellow"
    assert classify(12.0).level == "orange"
    assert classify(25.0).level == "red"
    verdict = gate(12.0)
    assert verdict["exceeded"] is True
    assert verdict["thresholds"] == {"yellow": 5.0, "orange": 10.0, "red": 20.0}


# -- 凭据 -------------------------------------------------------------------


def test_credential_ref_exposes_only_fingerprint_and_tail():
    ref = register("db-read", "super-secret-value-1234")
    dumped = ref.to_dict()
    assert "super-secret-value-1234" not in str(dumped)
    assert ref.tail == "1234"
    assert len(ref.fingerprint) == 16
    assert dumped["masked"].startswith("****")
    assert ref.permissions["owner_read"] is True
    assert ref.permissions["deny_other"] is True


def test_assert_no_secret_raises_on_plaintext():
    with pytest.raises(CredentialPolicyError):
        assert_no_secret({"api_key": "sk-abcdefghijklmnopqrstuvwxyz"})


def test_assert_no_secret_passes_clean_data():
    assert_no_secret({"name": "node", "tags": ["audit", "truth"]}) is None
