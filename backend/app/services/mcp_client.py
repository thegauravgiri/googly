"""Alias module re-exporting external MCP client manager utilities."""

from app.services.external_mcp import (
    MCP_CLIENT_INFO,
    MCP_PROTOCOL_VERSION,
    call_external_mcp_tool,
    decrypt_server_headers,
    test_external_mcp_server,
)

__all__ = [
    "MCP_CLIENT_INFO",
    "MCP_PROTOCOL_VERSION",
    "decrypt_server_headers",
    "test_external_mcp_server",
    "call_external_mcp_tool",
]
