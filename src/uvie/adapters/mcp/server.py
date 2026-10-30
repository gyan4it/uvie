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
from uvie.domain.ports import TaskRouter

logger = logging.getLogger(__name__)


class UvieMCPServer:
    """UVIE Model Context Protocol server."""

    def __init__(
        self,
        image_service: ImageAnalysisService,
        color_service: ColorAnalysisService,
        document_service: DocumentAnalysisService,
        allowed_roots: list[str],
    ) -> None:
        self._server = Server("uvie")
        self._registry = ToolRegistry(
            image_service=image_service,
            color_service=color_service,
            document_service=document_service,
            allowed_roots=allowed_roots,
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


def build_default_server() -> UvieMCPServer:
    """Build an MCP server wired with fake (no-model) adapters.

    Used so the MCP server is discoverable and callable without downloading
    any model. Real-model adapters require explicit benchmark and licence
    approval; swap them in via configuration before enabling real inference.
    """
    from uvie.adapters.models.ollama_adapter import OllamaAdapter
    from uvie.application.image_analysis_service import ImageAnalysisService

    class _FakeTaskRouter(TaskRouter):
        def route(self, request: Any) -> str:
            return "ollama"

        def supports(self, task: str) -> bool:
            return task in ("image.analyze", "visual_question")

        def capabilities(self) -> dict[str, Any]:
            return {}

        def health_check(self) -> dict[str, Any]:
            return {"status": "healthy"}

        def analyze_image(self, asset: Any, question: str, options: dict[str, Any]) -> Any:
            raise NotImplementedError

        def analyze_video(self, asset: Any, question: str, options: dict[str, Any]) -> Any:
            raise NotImplementedError

        def close(self) -> None:
            return None

    from uvie.application.result_normalizer import DefaultResultNormalizer

    adapter = OllamaAdapter(
        base_url="http://127.0.0.1:11434",
        model_id="CONFIGURE_AFTER_BENCHMARK",
    )
    router = _FakeTaskRouter()
    normalizer = DefaultResultNormalizer()
    image_service = ImageAnalysisService(router, normalizer, {"ollama": adapter})

    from uvie.intelligence.cv import PillowColorAnalyzer
    from uvie.intelligence.ocr.tesseract_adapter import TesseractOCRAdapter

    color_service = ColorAnalysisService(PillowColorAnalyzer())
    document_service = DocumentAnalysisService(TesseractOCRAdapter())

    return UvieMCPServer(
        image_service=image_service,
        color_service=color_service,
        document_service=document_service,
        allowed_roots=["C:/UVIE/workspace"],
    )


async def _amain() -> None:
    server = build_default_server()
    async with stdio_server() as (read_stream, write_stream):
        await server.run(read_stream, write_stream)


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
