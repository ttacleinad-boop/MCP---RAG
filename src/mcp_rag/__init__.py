"""Boop MCP–RAG: source-independent retrieval and MCP orchestration contracts."""

from .contracts import ContextDocument, ContextPayload, OrchestrationRequest, OrchestrationResponse, ToolDefinition, ToolResult
from .orchestrator import ContextRouter
from .reference import InMemoryKnowledgeBase, InMemorySessionStore, LocalMCPHost

__all__ = [
    "ContextDocument",
    "ContextPayload",
    "ContextRouter",
    "InMemoryKnowledgeBase",
    "InMemorySessionStore",
    "LocalMCPHost",
    "OrchestrationRequest",
    "OrchestrationResponse",
    "ToolDefinition",
    "ToolResult",
]
