"""MCP server adapter for UVIE.

Exposes the approved UVIE tools over the Model Context Protocol using
local stdio transport (the OpenCode integration target). The server is
model-agnostic: it delegates to application services and replaceable
adapters, so any MCP-compatible AI client can discover and invoke UVIE.
"""

from __future__ import annotations

import asyncio
import json
import logging
import sys
from typing import Any

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import TextContent, Tool

from uvie.adapters.mcp.tools import ToolRegistry
from uvie.application.color_analysis_service import ColorAnalysisService
from uvie.application.document_analysis_service import DocumentAnalysisService
from uvie.application.image_analysis_service import ImageAnalysisService
from uvie.application.ollama_model_service import OllamaModelService
from uvie.application.pdf_analysis_service import PDFAnalysisService
from uvie.application.video_analysis_service import VideoAnalysisService
from uvie.application.visual_reasoning_service import VisualReasoningOrchestrator

logger = logging.getLogger(__name__)


class UvieMCPServer:
    """UVIE Model Context Protocol server."""

    def __init__(
        self,
        image_service: ImageAnalysisService,
        color_service: ColorAnalysisService,
        document_service: DocumentAnalysisService,
        allowed_roots: list[str],
        video_service: VideoAnalysisService | None = None,
        orchestrator: VisualReasoningOrchestrator | None = None,
        pdf_service: PDFAnalysisService | None = None,
        ollama_service: OllamaModelService | None = None,
    ) -> None:
        self._server = Server("uvie")
        self._orchestrator = orchestrator
        self._ollama_service = ollama_service
        self._registry = ToolRegistry(
            image_service=image_service,
            color_service=color_service,
            document_service=document_service,
            allowed_roots=allowed_roots,
            video_service=video_service,
            orchestrator=orchestrator,
            pdf_service=pdf_service,
        )
        self._register_handlers()

    def _register_handlers(self) -> None:
        server = self._server

        @server.list_tools()
        async def list_tools() -> list[Tool]:
            return [
                Tool(
                    name=tool["name"],
                    title=tool.get("title"),
                    description=tool.get("description"),
                    inputSchema=tool["inputSchema"],
                )
                for tool in self._registry.list_tools()
            ]

        @server.call_tool()
        async def call_tool(name: str, arguments: dict[str, Any]) -> list[TextContent]:
            result = self._registry.call_tool(name, arguments or {})
            text = json.dumps(result, ensure_ascii=False, default=str)
            return [TextContent(type="text", text=text)]

    def create_initialization_options(self) -> Any:
        return self._server.create_initialization_options()

    async def run(self, read_stream: Any, write_stream: Any) -> None:
        await self._server.run(
            read_stream,
            write_stream,
            self.create_initialization_options(),
        )

    def close(self) -> None:
        service = getattr(self, "_ollama_service", None)
        if service is not None:
            try:
                service.close()
            except Exception:  # noqa: BLE001, S110
                pass


def build_default_server() -> UvieMCPServer:
    """Build an MCP server wired with real adapters from configuration.

    Reads model ID and allowed roots from config (YAML + env overrides).
    Real-model inference requires explicit benchmark and licence approval;
    the configured model ID must be set in .env before enabling it.
    """
    import os
    from pathlib import Path

    from uvie.application.config_loader import load_config

    config_path = None
    for candidate in [
        Path(__file__).resolve().parents[3] / "config.yaml",
        Path.cwd() / "config.yaml",
        Path("C:/UVIE/uvie/config.yaml"),
    ]:
        if candidate and Path(candidate).exists():
            config_path = candidate
            break
    config = load_config(config_path)

    # Phase C1.2: shared dependency construction with the REST application so
    # both transports use the same service graph and one canonical orchestrator.
    from uvie.application.default_dependencies import build_default_dependencies

    deps = build_default_dependencies(config)
    image_service = deps.image_service
    color_service = deps.color_service
    document_service = deps.document_service
    video_service = deps.video_service
    orchestrator = deps.orchestrator

    allowed_roots = list(config.security.allowed_input_roots) or []
    # Merge explicitly registered project roots (Phase 14 state file).
    try:
        import json as _json
        from pathlib import Path as _Path

        state_file = _Path.home() / ".uvie" / "project_roots.json"
        if state_file.exists():
            data = _json.loads(state_file.read_text(encoding="utf-8"))
            if isinstance(data, list):
                for r in data:
                    if r not in allowed_roots:
                        allowed_roots.append(str(r))
    except Exception:  # noqa: BLE001, S110
        pass
    if not allowed_roots:
        import os

        from uvie.application.config_loader import parse_roots

        env_roots = (
            os.environ.get("UVIE_ALLOWED_INPUT_ROOTS")
            or os.environ.get("UVIE_SECURITY__ALLOWED_INPUT_ROOTS")
            or ""
        )
        if env_roots:
            allowed_roots = parse_roots(env_roots)
    return UvieMCPServer(
        image_service=image_service,
        color_service=color_service,
        document_service=document_service,
        allowed_roots=allowed_roots,
        video_service=video_service,
        orchestrator=orchestrator,
        pdf_service=deps.pdf_service,
        ollama_service=deps.ollama_service,
    )


async def _amain() -> None:
    server = build_default_server()
    try:
        async with stdio_server() as (read_stream, write_stream):
            await server.run(read_stream, write_stream)
    finally:
        server.close()


def main() -> None:
    """Entry point for the UVIE MCP server (stdio transport)."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(name)s %(levelname)s %(message)s",
        stream=sys.stderr,
    )
    asyncio.run(_amain())


if __name__ == "__main__":
    main()
