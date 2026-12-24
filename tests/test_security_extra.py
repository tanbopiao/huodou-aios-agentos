"""安全治理补充：Merkle-DAG 多父校验、ZKP 占位异常、凭据权限与指纹稳定性。"""

import pytest

from agentos.security.merkle_dag import MerkleChain, GENESIS_HASH
from agentos.security.zkp import ZKPNotImplementedError, prove, verify_proof, commitment
from agentos.security.credentials import register, check_permission, CredentialPolicyError


def test_dag_multi_parent_append_and_verify():
    chain = MerkleChain()
    b1 = chain.append("B1", {"v": 1})
    b2 = chain.append("B2", {"v": 2})
    b3 = chain.append_dag("B3", {"v": 3}, ["B1", "B2"])
    assert b3.parents == ["B1", "B2"]
    report = chain.verify()
    assert report.ok is True
    assert report.tampered == []


def test_dag_missing_parent_detected():
    chain = MerkleChain()
    chain.append("B1", {"v": 1})
    block = chain.append_dag("B2", {"v": 2}, ["B1"])
    block.parents = ["B-missing"]
    report = chain.verify([block])
    assert report.ok is False
    assert "B-missing" in report.missing


def test_dag_tampered_payload_detected():
    chain = MerkleChain()
    chain.append("B1", {"v": 1})
    chain.append("B2", {"v": 2})
    blocks = chain.blocks()
    blocks[1].payload = {"v": 999}
    report = chain.verify(blocks)
    assert report.ok is False
    assert "B2" in report.tampered


def test_zkp_prove_and_verify_proof_parked():
    with pytest.raises(ZKPNotImplementedError):
        prove({"statement": "x < y"})
    with pytest.raises(ZKPNotImplementedError):
        verify_proof({"proof": "p"}, {"public": {}})


def test_zkp_commitment_deterministic():
    inputs = {"node": "N1", "value": 7}
    assert commitment(inputs) == commitment(inputs)
    assert commitment(inputs) != commitment({"node": "N1", "value": 8})


def test_credential_fingerprint_stable_and_tail_masked():
    ref = register("db-read", "super-secret-value-1234")
    again = register("db-read", "super-secret-value-1234")
    assert ref.fingerprint == again.fingerprint
    assert ref.tail == "1234"
    assert check_permission(ref, "read") is True
    assert check_permission(ref, "write") is True
    assert check_permission(ref, "admin") is False


def test_credential_rejects_empty_secret():
    with pytest.raises(CredentialPolicyError):
        register("empty", "")


def test_genesis_hash_constant():
    assert GENESIS_HASH == "0" * 64
