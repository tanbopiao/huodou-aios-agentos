"""外部数据库 / 向量库 / 远端账本占位适配器：未实现即抛明确异常。"""

import pytest

from agentos.core.storage import (
    ExternalDatabaseAdapter,
    VectorStoreAdapter,
    RemoteLedgerAdapter,
    StorageUnavailableError,
)


def test_database_adapter_parked():
    with pytest.raises(StorageUnavailableError):
        ExternalDatabaseAdapter().query("select 1")


def test_vector_store_adapter_parked():
    with pytest.raises(StorageUnavailableError):
        VectorStoreAdapter().search([0.1, 0.2])
    with pytest.raises(StorageUnavailableError):
        VectorStoreAdapter().upsert("id", [0.1])


def test_remote_ledger_adapter_parked():
    with pytest.raises(StorageUnavailableError):
        RemoteLedgerAdapter().reconcile([], [])


def test_local_json_store_round_trip(tmp_path):
    from agentos.core.storage import LocalJsonStore

    store = LocalJsonStore(base_dir=tmp_path / "store")
    store.put("truth", "entry-1", {"purity": 88.5})
    assert store.get("truth", "entry-1")["purity"] == 88.5
    assert store.get("truth", "missing", default=None) is None
    assert store.list_namespace("truth")["entry-1"]["purity"] == 88.5
    assert store.delete("truth", "entry-1") is True
    assert store.delete("truth", "entry-1") is False


def test_local_jsonl_store_append_and_read(tmp_path):
    from agentos.core.storage import LocalJsonlStore

    store = LocalJsonlStore(base_dir=tmp_path / "state", name="ledger")
    store.append({"operator_id": 1, "state": "ok"})
    store.append({"operator_id": 2, "state": "degraded"})
    records = store.read_all()
    assert len(records) == 2
    assert records[0]["operator_id"] == 1
