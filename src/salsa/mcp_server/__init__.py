"""Read-only MCP server on Lambda, protected by a bearer token.

A few task-shaped tools that call only `salsa.service`. Named `mcp_server` so it does not
shadow the `mcp` SDK package.
"""
