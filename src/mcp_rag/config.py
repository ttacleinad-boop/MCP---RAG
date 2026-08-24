"""Validation for installation-time adapter choices; this module opens no external connections."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class RuntimeConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    environment: Literal["development", "test", "production"] = "development"
    request_timeout_seconds: int = Field(default=30, ge=1, le=300)
    max_context_documents: int = Field(default=5, ge=1, le=50)


class SessionStoreConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    adapter: Literal["memory", "redis", "postgres"] = "memory"


class RetrievalConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ingestion_adapter: Literal["memory_keyword", "custom"] = "memory_keyword"
    retriever_adapter: Literal["memory_keyword", "pgvector", "qdrant", "custom"] = "memory_keyword"
    chunk_size_words: int = Field(default=160, ge=10, le=10_000)
    chunk_overlap_words: int = Field(default=20, ge=0, le=1_000)


class MCPConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    host_adapter: Literal["in_process", "stdio", "http_sse", "custom"] = "in_process"


class TelemetryConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    adapter: Literal["opentelemetry_api", "otlp", "custom"] = "opentelemetry_api"
    otlp_endpoint: str | None = None


class GatewayConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    authentication_adapter: str | None = None
    authorization_adapter: str | None = None
    rate_limit_adapter: str | None = None


class InstallationConfig(BaseModel):
    """Typed description of adapters; adapter construction remains outside this package."""

    model_config = ConfigDict(extra="forbid")

    runtime: RuntimeConfig = Field(default_factory=RuntimeConfig)
    session_store: SessionStoreConfig = Field(default_factory=SessionStoreConfig)
    retrieval: RetrievalConfig = Field(default_factory=RetrievalConfig)
    mcp: MCPConfig = Field(default_factory=MCPConfig)
    telemetry: TelemetryConfig = Field(default_factory=TelemetryConfig)
    gateway: GatewayConfig = Field(default_factory=GatewayConfig)


def load_config(path: str | Path) -> InstallationConfig:
    """Read and validate a configuration document without contacting its named services."""
    return InstallationConfig.model_validate(json.loads(Path(path).read_text(encoding="utf-8")))
