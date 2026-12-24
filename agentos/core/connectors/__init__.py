"""MCP / A2A 网关适配层占位接口（PARKED-NONBLOCKING）。

适配层只定义接口契约与边界；不持有凭据明文，不建立真实网络连接。
外部通道授权就位后再填充实现。
"""

from __future__ import annotations

from typing import Any, Dict, Optional


class ConnectorUnavailableError(Exception):
    """连接器未授权 / 未实现，处于 PARKED-NONBLOCKING 边界。"""


class MCPGatewayAdapter:
    """Model Context Protocol 工具网关占位。"""

    protocol = "mcp"
    status = "PARKED-NONBLOCKING"
    pending_authorization = "AIOS-6"

    def __init__(self, endpoint_ref: Optional[str] = None) -> None:
        self.endpoint_ref = endpoint_ref  # 仅引用标识，不含凭据

    def contract(self) -> Dict[str, Any]:
        return {
            "name": "mcp_gateway",
            "protocol": self.protocol,
            "status": self.status,
            "pending_authorization": self.pending_authorization,
            "methods": ["list_tools", "call_tool"],
            "holds_credential": False,
            "network_connection": False,
        }

    def list_tools(self) -> Dict[str, Any]:
        raise ConnectorUnavailableError(
            "MCP 工具网关处于 PARKED-NONBLOCKING：骨架未接入外部工具协议。"
        )

    def call_tool(self, tool_name: str, arguments: Dict[str, Any]) -> Any:
        raise ConnectorUnavailableError(
            f"MCP 工具 {tool_name} 处于 PARKED-NONBLOCKING：不执行外部调用。"
        )


class A2AAgentAdapter:
    """Agent-to-Agent 通信网关占位。"""

    protocol = "a2a"
    status = "PARKED-NONBLOCKING"
    pending_authorization = "AIOS-6"

    def contract(self) -> Dict[str, Any]:
        return {
            "name": "a2a_agent_channel",
            "protocol": self.protocol,
            "status": self.status,
            "pending_authorization": self.pending_authorization,
            "methods": ["send_message"],
            "holds_credential": False,
            "network_connection": False,
        }

    def send_message(self, target_agent: str, payload: Dict[str, Any]) -> Any:
        raise ConnectorUnavailableError(
            "A2A 通信通道处于 PARKED-NONBLOCKING：未授权跨主体消息传递。"
        )
