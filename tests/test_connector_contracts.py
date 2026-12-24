"""外部适配器占位契约：异常路径、接口形状、权限边界；不建立网络连接、不持有凭据。"""

import pytest

from agentos.core.storage import (
    ExternalDatabaseAdapter,
    RemoteLedgerAdapter,
    StorageUnavailableError,
    VectorStoreAdapter,
)
from agentos.core.connectors import (
    A2AAgentAdapter,
    ConnectorUnavailableError,
    MCPGatewayAdapter,
)


def test_database_adapter_raises_and_contract_is_parked():
    adapter = ExternalDatabaseAdapter(connection_ref="local-ref-only")
    with pytest.raises(StorageUnavailableError):
        adapter.query("SELECT 1")
    contract = adapter.contract()
    assert contract["status"] == "PARKED-NONBLOCKING"
    assert contract["holds_credential"] is False
    assert contract["network_connection"] is False
    assert "query" in contract["methods"]


def test_vector_store_adapter_raises_on_both_methods():
    adapter = VectorStoreAdapter()
    with pytest.raises(StorageUnavailableError):
        adapter.upsert("id", [0.1, 0.2])
    with pytest.raises(StorageUnavailableError):
        adapter.search([0.1, 0.2])
    contract = adapter.contract()
    assert contract["holds_credential"] is False
    assert contract["network_connection"] is False


def test_remote_ledger_adapter_raises():
    adapter = RemoteLedgerAdapter()
    with pytest.raises(StorageUnavailableError):
        adapter.reconcile([], [])
    contract = adapter.contract()
    assert contract["pending_authorization"] == "AIOS-16"


def test_mcp_gateway_contract_and_error_path():
    adapter = MCPGatewayAdapter(endpoint_ref="local-ref-only")
    with pytest.raises(ConnectorUnavailableError):
        adapter.list_tools()
    with pytest.raises(ConnectorUnavailableError):
        adapter.call_tool("tool_x", {})
    contract = adapter.contract()
    assert contract["protocol"] == "mcp"
    assert contract["holds_credential"] is False
    assert contract["network_connection"] is False


def test_a2a_channel_contract_and_error_path():
    adapter = A2AAgentAdapter()
    with pytest.raises(ConnectorUnavailableError):
        adapter.send_message("agent-y", {"payload": {}})
    contract = adapter.contract()
    assert contract["protocol"] == "a2a"
    assert contract["holds_credential"] is False
    assert contract["network_connection"] is False


def test_registry_lists_five_parked_connector_contracts(registry):
    contracts = registry.connector_contracts()
    assert len(contracts) == 5
    for contract in contracts:
        assert contract["status"] == "PARKED-NONBLOCKING"
        assert contract["blocked_capability"]
        assert contract["pending_authorization"]


def test_adapters_do_not_store_plaintext_credential():
    db = ExternalDatabaseAdapter(connection_ref="ref-only")
    mcp = MCPGatewayAdapter(endpoint_ref="ref-only")
    dumped = str(db.contract()) + str(mcp.contract())
    for forbidden in ("password", "secret", "private_key", "token="):
        assert forbidden not in dumped.lower()
