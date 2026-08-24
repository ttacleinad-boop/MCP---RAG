"""Deterministic orchestrator that keeps RAG and MCP adapters decoupled."""

from __future__ import annotations

from uuid import uuid4

from opentelemetry import trace

from .contracts import ContextPayload, OrchestrationRequest, OrchestrationResponse, RouteKind
from .interfaces import MCPHost, QueryRetriever, SessionStore


class ContextRouter:
    """Assemble context first; execute a tool only when explicitly requested."""

    def __init__(self, retriever: QueryRetriever, mcp_host: MCPHost, session_store: SessionStore) -> None:
        self._retriever = retriever
        self._mcp_host = mcp_host
        self._session_store = session_store
        self._tracer = trace.get_tracer("boop.mcp_rag.context_router")

    def handle(self, request: OrchestrationRequest) -> OrchestrationResponse:
        trace_id = uuid4().hex
        with self._tracer.start_as_current_span("mcp_rag.orchestrate") as span:
            span.set_attribute("mcp_rag.trace_id", trace_id)
            span.set_attribute("mcp_rag.session_id", request.session_id)
            span.set_attribute("mcp_rag.context_limit", request.context_limit)
            previous = self._session_store.load(request.session_id)
            retrieved = self._retriever.retrieve(request.query, request.context_limit)
            available_tools = self._mcp_host.list_tools()
            context = ContextPayload(
                session_id=request.session_id,
                user_query=request.query,
                retrieved_context=retrieved,
                available_tools=available_tools,
                metadata={**request.metadata, "prior_interaction_count": previous.get("interaction_count", 0)},
            )
            tool_result = None
            route = RouteKind.CONTEXT_ONLY
            if request.requested_tool is not None:
                route = RouteKind.TOOL
                span.set_attribute("mcp_rag.requested_tool", request.requested_tool)
                tool_result = self._mcp_host.execute_tool(request.requested_tool, request.tool_arguments)
                span.set_attribute("mcp_rag.tool_error", tool_result.is_error)
            self._session_store.save(
                request.session_id,
                {"interaction_count": int(previous.get("interaction_count", 0)) + 1, "last_query": request.query},
            )
            span.set_attribute("mcp_rag.retrieved_context_count", len(retrieved))
            return OrchestrationResponse(route=route, context=context, tool_result=tool_result, trace_id=trace_id)
