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
from uvie.application.video_analysis_service import VideoAnalysisService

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
    ) -> None:
        self._server = Server("uvie")
        self._registry = ToolRegistry(
            image_service=image_service,
            color_service=color_service,
            document_service=document_service,
            allowed_roots=allowed_roots,
            video_service=video_service,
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
    """Build an MCP server wired with real adapters from configuration.

    Reads model ID and allowed roots from config (YAML + env overrides).
    Real-model inference requires explicit benchmark and licence approval;
    the configured model ID must be set in .env before enabling it.
    """
    import os
    from pathlib import Path

    from uvie.adapters.models.ollama_adapter import OllamaAdapter
    from uvie.application.config_loader import load_config
    from uvie.application.image_analysis_service import ImageAnalysisService
    from uvie.application.result_normalizer import DefaultResultNormalizer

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

    from uvie.application.routing import PolicyTaskRouter, RoutingPolicy

    adapter = OllamaAdapter(
        base_url=str(config.models.ollama.base_url),
        model_id=str(config.models.ollama.model_id),
        timeout_seconds=int(config.models.ollama.timeout_seconds),
        max_input_dimension=int(config.vision.default_max_dimension),
    )
    router = PolicyTaskRouter(
        {"ollama": adapter},
        RoutingPolicy(
            task_to_adapter={
                "image.analyze": "ollama",
                "visual_question": "ollama",
                "image.layout": "ollama",
            }
        ),
    )
    normalizer = DefaultResultNormalizer()
    cache = None
    if config.processing.cache_enabled:
        from uvie.application.cache import CacheManager

        cache_root = (
            Path(config.processing.cache_dir).expanduser()
            if config.processing.cache_dir
            else Path.home() / ".uvie" / "vlm_cache"
        )
        cache = CacheManager(cache_root)
    image_service = ImageAnalysisService(router, normalizer, {"ollama": adapter}, cache=cache)

    from uvie.intelligence.cv import PillowColorAnalyzer
    from uvie.intelligence.ocr.tesseract_adapter import TesseractOCRAdapter

    color_service = ColorAnalysisService(PillowColorAnalyzer())
    # Phase 16.3: quality-gated preprocessing. It is a no-op on images whose
    # measured quality is already readable and falls back to the untouched
    # source on failure, so the default OCR contract is unchanged.
    document_service = DocumentAnalysisService(TesseractOCRAdapter(preprocess="adaptive"))

    from uvie.application.video_analysis_service import VideoAnalysisService
    from uvie.intelligence.video import OpenCVVideoProcessor

    video_service = VideoAnalysisService(OpenCVVideoProcessor())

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
