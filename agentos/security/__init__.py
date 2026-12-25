"""安全子包：哈希链、熔断、承诺校验、角色隔离、漂移闸门、凭据约束。"""

from .merkle_dag import MerkleChain, ChainBlock, block_hash, GENESIS_HASH
from .efuse import EfuseController, FusedBranch
from .zkp import verify_commitments, commitment, ZKPNotImplementedError
from .role_isolation import check_isolation, IsolationReport, Leak
from .drift_gate import classify, gate, DriftVerdict
from .credentials import CredentialRef, register, assert_no_secret, PERMISSIONS_600
from .prompt_injection import scan, scan_document, InjectionReport, InjectionHit

__all__ = [
    "MerkleChain",
    "ChainBlock",
    "block_hash",
    "GENESIS_HASH",
    "EfuseController",
    "FusedBranch",
    "verify_commitments",
    "commitment",
    "ZKPNotImplementedError",
    "check_isolation",
    "IsolationReport",
    "Leak",
    "classify",
    "gate",
    "DriftVerdict",
    "CredentialRef",
    "register",
    "assert_no_secret",
    "PERMISSIONS_600",
    "scan",
    "scan_document",
    "InjectionReport",
    "InjectionHit",
]
