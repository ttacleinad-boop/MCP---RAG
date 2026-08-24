"""Run the Boop MCP–RAG server with the MCP SDK transport selected by the runtime."""

from mcp_rag.mcp_server import mcp


if __name__ == "__main__":
    mcp.run()
