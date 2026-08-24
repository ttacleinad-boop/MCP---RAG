"""Local operational checks for the Boop MCP–RAG foundation."""

from __future__ import annotations

import argparse
import json

from pydantic import BaseModel, Field

from .contracts import OrchestrationRequest, ToolDefinition
from .orchestrator import ContextRouter
from .reference import InMemoryKnowledgeBase, InMemorySessionStore, LocalMCPHost


class EchoInput(BaseModel):
    message: str = Field(min_length=1)


def _build_demo_router() -> ContextRouter:
    knowledge = InMemoryKnowledgeBase()
    knowledge.ingest("demo_reference", "MCP tools are transport-neutral. RAG context is retrieved before optional tool execution.")
    host = LocalMCPHost()
    host.register_tool(
        ToolDefinition(name="echo", description="Return a validated message for local verification.", input_schema=EchoInput.model_json_schema()),
        EchoInput,
        lambda values: {"message": values.message},
    )
    return ContextRouter(knowledge, host, InMemorySessionStore())


def main() -> int:
    parser = argparse.ArgumentParser(description="Inspect or demonstrate the local MCP–RAG foundation.")
    subcommands = parser.add_subparsers(dest="command", required=True)
    subcommands.add_parser("status", help="Print installed local adapters and extension points.")
    demo = subcommands.add_parser("demo", help="Run deterministic local context and optional tool routing.")
    demo.add_argument("--query", default="How does MCP work?")
    demo.add_argument("--message", help="If supplied, explicitly route the local echo tool.")
    arguments = parser.parse_args()

    if arguments.command == "status":
        print(
            json.dumps(
                {
                    "status": "ready",
                    "runtime": "local_reference",
                    "installed_adapters": ["in_memory_keyword_retrieval", "in_memory_session_store", "in_process_mcp_host"],
                    "uninstalled_adapters": ["model_provider", "postgres", "redis", "pgvector", "qdrant", "remote_mcp", "otlp_exporter"],
                },
                indent=2,
            )
        )
        return 0

    request = OrchestrationRequest(
        session_id="cli-demo",
        query=arguments.query,
        requested_tool="echo" if arguments.message else None,
        tool_arguments={"message": arguments.message} if arguments.message else {},
    )
    print(json.dumps(_build_demo_router().handle(request).model_dump(mode="json"), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
