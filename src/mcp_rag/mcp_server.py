"""Official MCP surface for the local reference RAG foundation."""

from __future__ import annotations

from typing import Any

from mcp.server import MCPServer

from .contracts import OrchestrationRequest
from .orchestrator import ContextRouter
from .reference import InMemoryKnowledgeBase, InMemorySessionStore, LocalMCPHost


knowledge_base = InMemoryKnowledgeBase()
mcp_host = LocalMCPHost()
session_store = InMemorySessionStore()
router = ContextRouter(knowledge_base, mcp_host, session_store)
mcp = MCPServer("Boop MCP-RAG")


@mcp.tool()
def rag_status() -> dict[str, Any]:
    """Return installed reference adapters and explicitly uninstalled production extension points."""
    return {
        "status": "ready",
        "runtime": "local_reference",
        "installed_adapters": {
            "ingestion": "in_memory_keyword",
            "retrieval": "in_memory_keyword",
            "session_store": "in_memory",
            "mcp_host": "in_process",
            "telemetry": "opentelemetry_api",
        },
        "install_time_adapters": ["postgres", "redis", "pgvector", "qdrant", "remote_mcp_stdio", "remote_mcp_http", "grpc", "otlp"],
    }


@mcp.tool()
def rag_ingest_text(source_id: str, content: str, metadata: dict[str, Any] | None = None) -> dict[str, Any]:
    """Index operator-supplied text in the local reference store; it never fetches external content."""
    chunks = knowledge_base.ingest(source_id=source_id, content=content, metadata=metadata)
    return {"source_id": source_id, "chunks_indexed": chunks, "storage": "in_memory"}


@mcp.tool()
def rag_orchestrate(
    session_id: str,
    query: str,
    context_limit: int = 5,
    requested_tool: str | None = None,
    tool_arguments: dict[str, Any] | None = None,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Assemble retrieval context and optionally route one explicit tool invocation."""
    result = router.handle(
        OrchestrationRequest(
            session_id=session_id,
            query=query,
            context_limit=context_limit,
            requested_tool=requested_tool,
            tool_arguments=tool_arguments or {},
            metadata=metadata or {},
        )
    )
    return result.model_dump(mode="json")


@mcp.tool()
def rag_list_tools() -> list[dict[str, Any]]:
    """Return locally registered transport-neutral tool definitions."""
    return [tool.model_dump(mode="json") for tool in mcp_host.list_tools()]
