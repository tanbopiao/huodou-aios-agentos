"""Merkle 哈希链完整性与篡改 / 缺失检出。"""

from agentos.security.merkle_dag import MerkleChain, block_hash, GENESIS_HASH


def test_append_and_root():
    chain = MerkleChain()
    chain.append("B1", {"v": 1})
    chain.append("B2", {"v": 2})
    assert chain.height == 2
    assert chain.chain_root == chain.blocks()[-1].hash
    assert chain.blocks()[0].previous_hash == GENESIS_HASH


def test_verify_intact_chain():
    chain = MerkleChain()
    chain.append("B1", {"v": 1})
    chain.append("B2", {"v": 2})
    report = chain.verify()
    assert report.ok is True
    assert report.tampered == []


def test_tampered_payload_detected():
    chain = MerkleChain()
    b1 = chain.append("B1", {"v": 1})
    chain.append("B2", {"v": 2})
    # 篡改第二块 payload，但保留旧 hash → 哈希不匹配
    tampered_blocks = chain.blocks()
    tampered_blocks[1].payload = {"v": 999}
    report = chain.verify(tampered_blocks)
    assert report.ok is False
    assert "B2" in report.tampered


def test_broken_previous_hash_detected():
    chain = MerkleChain()
    chain.append("B1", {"v": 1})
    b2 = chain.append("B2", {"v": 2})
    blocks = chain.blocks()
    blocks[1].previous_hash = "f" * 64
    report = chain.verify(blocks)
    assert report.ok is False
    assert "B2" in report.tampered


def test_block_hash_deterministic():
    h1 = block_hash("B1", {"a": 1}, GENESIS_HASH)
    h2 = block_hash("B1", {"a": 1}, GENESIS_HASH)
    assert h1 == h2
    assert h1 != block_hash("B1", {"a": 2}, GENESIS_HASH)


def test_export_structure():
    chain = MerkleChain()
    chain.append("B1", {"v": 1})
    exported = chain.export()
    assert exported["chain_root"] == chain.chain_root
    assert len(exported["blocks"]) == 1
