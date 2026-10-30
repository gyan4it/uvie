"""UVIE REST API server entry point.

Runs the FastAPI application over uvicorn. Intended for local loopback use
by MCP-compatible AI clients and the Python SDK.
"""

from __future__ import annotations

import uvicorn

from uvie.api.app import create_default_app
from uvie.domain.config import UvieConfig


def serve(
    *,
    host: str = "127.0.0.1",
    port: int = 8765,
    config: UvieConfig | None = None,
) -> None:
    """Start the UVIE REST API server on ``host:port``."""
    app = create_default_app(config=config)
    uvicorn.run(app, host=host, port=port, log_level="info")


def main() -> None:
    """CLI entry point: ``uvie serve`` runs the REST API."""
    serve()


if __name__ == "__main__":
    main()
