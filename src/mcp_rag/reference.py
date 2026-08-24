"""Local reference adapters; replace these through the interfaces at installation time."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Callable

from pydantic import BaseModel, ValidationError

from .contracts import ContextDocument, ToolDefinition, ToolResult


_TOKEN = re.compile(r"[a-z0-9_]+")


def _tokens(value: str) -> set[str]:
    return set(_TOKEN.findall(value.lower()))


def _chunks(content: str, size: int = 160, overlap: int = 20) -> list[str]:
    words = content.split()
    if not words:
        return []
    if len(words) <= size:
        return [" ".join(words)]
    pieces: list[str] = []
    start = 0
    while start < len(words):
        pieces.append(" ".join(words[start : start + size]))
        if start + size >= len(words):
            break
        start += size - overlap
    return pieces


@dataclass(frozen=True)
class _IndexedChunk:
    source_id: str
    content: str
    metadata: dict[str, Any]


class InMemoryKnowledgeBase:
    """Deterministic keyword reference adapter, not a production vector store."""

    def __init__(self) -> None:
        self._chunks: list[_IndexedChunk] = []

    def ingest(self, source_id: str, content: str, metadata: dict[str, Any] | None = None) -> int:
        if not source_id.strip() or not content.strip():
            raise ValueError("source_id and content must both be non-empty")
        pieces = _chunks(content)
        self._chunks.extend(
            _IndexedChunk(source_id=source_id, content=piece, metadata=dict(metadata or {})) for piece in pieces
        )
        return len(pieces)

    def retrieve(self, query: str, limit: int) -> list[ContextDocument]:
        if limit < 1:
            raise ValueError("limit must be at least 1")
        query_tokens = _tokens(query)
        if not query_tokens:
            return []
        scored: list[tuple[float, _IndexedChunk]] = []
        for indexed in self._chunks:
            overlap = query_tokens & _tokens(indexed.content)
            if overlap:
                scored.append((len(overlap) / len(query_tokens), indexed))
        scored.sort(key=lambda item: (-item[0], item[1].source_id, item[1].content))
        return [
            ContextDocument(source_id=item.source_id, content=item.content, score=score, metadata=item.metadata)
            for score, item in scored[:limit]
        ]


class InMemorySessionStore:
    """Ephemeral reference adapter; no data is written outside the process."""

    def __init__(self) -> None:
        self._sessions: dict[str, dict[str, Any]] = {}

    def load(self, session_id: str) -> dict[str, Any]:
        return dict(self._sessions.get(session_id, {}))

    def save(self, session_id: str, state: dict[str, Any]) -> None:
        self._sessions[session_id] = dict(state)


@dataclass(frozen=True)
class _RegisteredTool:
    definition: ToolDefinition
    input_model: type[BaseModel]
    handler: Callable[[BaseModel], dict[str, Any]]


class LocalMCPHost:
    """Transport-independent in-process MCP reference host with Pydantic inputs."""

    def __init__(self) -> None:
        self._tools: dict[str, _RegisteredTool] = {}

    def register_tool(
        self,
        definition: ToolDefinition,
        input_model: type[BaseModel],
        handler: Callable[[BaseModel], dict[str, Any]],
    ) -> None:
        if definition.name in self._tools:
            raise ValueError(f"Tool already registered: {definition.name}")
        self._tools[definition.name] = _RegisteredTool(definition, input_model, handler)

    def list_tools(self) -> list[ToolDefinition]:
        return [self._tools[name].definition for name in sorted(self._tools)]

    def execute_tool(self, tool_name: str, params: dict[str, Any]) -> ToolResult:
        registered = self._tools.get(tool_name)
        if registered is None:
            return ToolResult(tool_name=tool_name, is_error=True, output={"code": "tool_not_found"})
        try:
            valid_input = registered.input_model.model_validate(params)
        except ValidationError as error:
            return ToolResult(tool_name=tool_name, is_error=True, output={"code": "input_validation_failed", "detail": error.errors()})
        try:
            output = registered.handler(valid_input)
        except Exception as error:  # Handler exceptions remain a normalized boundary result.
            return ToolResult(tool_name=tool_name, is_error=True, output={"code": "tool_execution_failed", "detail": str(error)})
        return ToolResult(tool_name=tool_name, output=output)
