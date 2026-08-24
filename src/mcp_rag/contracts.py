"""Stable contracts at the orchestration, RAG, and MCP boundaries."""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ContextDocument(BaseModel):
    """A normalized context document returned by a retriever."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_id: str = Field(min_length=1)
    content: str = Field(min_length=1)
    score: float = Field(ge=0.0, le=1.0)
    metadata: dict[str, Any] = Field(default_factory=dict)


class ToolDefinition(BaseModel):
    """A transport-neutral MCP tool descriptor."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]{0,63}$")
    description: str = Field(min_length=1)
    input_schema: dict[str, Any] = Field(default_factory=dict)


class ToolResult(BaseModel):
    """Normalized tool result inserted into the orchestration response."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    tool_name: str
    output: dict[str, Any] = Field(default_factory=dict)
    is_error: bool = False


class ContextPayload(BaseModel):
    """The sole payload assembled at the orchestration boundary."""

    model_config = ConfigDict(extra="forbid")

    session_id: str = Field(min_length=1, max_length=200)
    user_query: str = Field(min_length=1, max_length=20_000)
    retrieved_context: list[ContextDocument] = Field(default_factory=list)
    available_tools: list[ToolDefinition] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class RouteKind(str, Enum):
    CONTEXT_ONLY = "context_only"
    TOOL = "tool"


class OrchestrationRequest(BaseModel):
    """Validated request accepted by the local reference orchestrator."""

    model_config = ConfigDict(extra="forbid")

    session_id: str = Field(min_length=1, max_length=200)
    query: str = Field(min_length=1, max_length=20_000)
    context_limit: int = Field(default=5, ge=1, le=50)
    requested_tool: str | None = None
    tool_arguments: dict[str, Any] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("requested_tool")
    @classmethod
    def validate_requested_tool(cls, value: str | None) -> str | None:
        if value is not None and not value:
            raise ValueError("requested_tool must be a non-empty tool name when supplied")
        return value


class OrchestrationResponse(BaseModel):
    """Result of a deterministic context and optional tool execution cycle."""

    model_config = ConfigDict(extra="forbid")

    route: RouteKind
    context: ContextPayload
    tool_result: ToolResult | None = None
    trace_id: str
