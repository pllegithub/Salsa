"""Shared, read-only query layer over the Postgres serving tables.

The API and the MCP server both call it; nothing else queries the database directly.
"""
