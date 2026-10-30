"""UVIE command-line interface.

Runs the UVIE Model Context Protocol server over stdio, the integration
target for OpenCode and any other MCP-compatible AI client.
"""

from __future__ import annotations

import sys

from uvie.adapters.mcp.server import main as mcp_main


def main() -> int:
    """Start the UVIE MCP server (stdio transport)."""
    try:
        mcp_main()
    except KeyboardInterrupt:
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
