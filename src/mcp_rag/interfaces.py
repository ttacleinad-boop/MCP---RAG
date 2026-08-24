"""Protocols for adapters that are selected only at installation time."""

from __future__ import annotations

from typing import Any, Protocol

from .contracts import ContextDocument, ToolDefinition, ToolResult


class IngestionPipeline(Protocol):
    """Parse, chunk, embed, and index approved source material."""

    def ingest(self, source_id: str, content: str, metadata: dict[str, Any] | None = None) -> int:
        """Add one approved source and return the number of indexed chunks."""


class QueryRetriever(Protocol):
    """Retrieve normalized context without exposing storage internals upstream."""

    def retrieve(self, query: str, limit: int) -> list[ContextDocument]:
        """Return relevant context in descending score order."""


class SessionStore(Protocol):
    """Keep ephemeral session state outside the orchestration implementation."""

    def load(self, session_id: str) -> dict[str, Any]:
        """Return the session snapshot or an empty dictionary."""

    def save(self, session_id: str, state: dict[str, Any]) -> None:
        """Persist the supplied session snapshot."""


class MCPHost(Protocol):
    """Discover and execute tools over a local or remote MCP transport."""

    def list_tools(self) -> list[ToolDefinition]:
        """Return exposed tool definitions."""

    def execute_tool(self, tool_name: str, params: dict[str, Any]) -> ToolResult:
        """Execute one schema-validated tool invocation."""
