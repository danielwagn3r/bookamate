"""The MCP server, served over stdio.

Every write operation (create, update, delete) gets its own tool, so the MCP
client can ask for approval. Logs go to stderr only: stdout carries the protocol.
"""

from mcp.server.mcpserver import MCPServer

mcp = MCPServer("bookamate")


def main() -> None:
    """Entry point of ``bookamate-mcp``."""
    mcp.run("stdio")
