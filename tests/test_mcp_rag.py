from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from mcp import Client
from pydantic import BaseModel, Field

from mcp_rag.config import load_config
from mcp_rag.contracts import OrchestrationRequest, RouteKind, ToolDefinition
from mcp_rag.mcp_server import mcp
from mcp_rag.orchestrator import ContextRouter
from mcp_rag.reference import InMemoryKnowledgeBase, InMemorySessionStore, LocalMCPHost


class EchoInput(BaseModel):
    message: str = Field(min_length=1)


class McpRagContractTests(unittest.TestCase):
    def setUp(self) -> None:
        self.knowledge = InMemoryKnowledgeBase()
        self.knowledge.ingest("architecture", "The context router retrieves RAG documents before optional MCP tool execution.", {"kind": "reference"})
        self.host = LocalMCPHost()
        self.host.register_tool(
            ToolDefinition(name="echo", description="Return a validated message.", input_schema=EchoInput.model_json_schema()),
            EchoInput,
            lambda values: {"message": values.message},
        )
        self.sessions = InMemorySessionStore()
        self.router = ContextRouter(self.knowledge, self.host, self.sessions)

    def test_context_route_retrieves_normalized_documents_and_discovers_tools(self) -> None:
        response = self.router.handle(OrchestrationRequest(session_id="session-a", query="What does the context router retrieve?"))
        self.assertEqual(response.route, RouteKind.CONTEXT_ONLY)
        self.assertEqual(response.context.retrieved_context[0].source_id, "architecture")
        self.assertEqual(response.context.available_tools[0].name, "echo")
        self.assertEqual(self.sessions.load("session-a")["interaction_count"], 1)

    def test_explicit_tool_route_validates_and_executes_tool(self) -> None:
        response = self.router.handle(
            OrchestrationRequest(session_id="session-b", query="Echo a message", requested_tool="echo", tool_arguments={"message": "validated"})
        )
        self.assertEqual(response.route, RouteKind.TOOL)
        self.assertFalse(response.tool_result.is_error)
        self.assertEqual(response.tool_result.output, {"message": "validated"})

    def test_installation_config_validates_without_opening_external_connections(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            configuration = Path(temporary_directory) / "config.json"
            configuration.write_text(
                json.dumps(
                    {
                        "runtime": {"environment": "production"},
                        "session_store": {"adapter": "postgres"},
                        "retrieval": {"ingestion_adapter": "custom", "retriever_adapter": "qdrant"},
                        "mcp": {"host_adapter": "http_sse"},
                        "telemetry": {"adapter": "otlp", "otlp_endpoint": "SET_AT_INSTALL_TIME"},
                        "gateway": {"authentication_adapter": "SET_AT_INSTALL_TIME"},
                    }
                ),
                encoding="utf-8",
            )
            loaded = load_config(configuration)
        self.assertEqual(loaded.session_store.adapter, "postgres")
        self.assertEqual(loaded.retrieval.retriever_adapter, "qdrant")

    def test_tool_schema_failure_is_returned_as_normalized_result(self) -> None:
        response = self.router.handle(
            OrchestrationRequest(session_id="session-c", query="Bad echo", requested_tool="echo", tool_arguments={"message": ""})
        )
        self.assertTrue(response.tool_result.is_error)
        self.assertEqual(response.tool_result.output["code"], "input_validation_failed")


class McpRagMcpSurfaceTests(unittest.IsolatedAsyncioTestCase):
    async def test_status_is_available_through_mcp(self) -> None:
        async with Client(mcp) as client:
            result = await client.call_tool("rag_status", {})
        self.assertEqual(result.structured_content["status"], "ready")
        self.assertEqual(result.structured_content["runtime"], "local_reference")

    async def test_ingest_and_orchestrate_are_available_through_mcp(self) -> None:
        async with Client(mcp) as client:
            ingested = await client.call_tool("rag_ingest_text", {"source_id": "mcp-test", "content": "MCP RAG uses decoupled context interfaces."})
            result = await client.call_tool("rag_orchestrate", {"session_id": "mcp-test", "query": "Which interfaces are decoupled?"})
        self.assertEqual(ingested.structured_content["chunks_indexed"], 1)
        self.assertEqual(result.structured_content["route"], "context_only")
        self.assertEqual(result.structured_content["context"]["retrieved_context"][0]["source_id"], "mcp-test")


if __name__ == "__main__":
    unittest.main()
