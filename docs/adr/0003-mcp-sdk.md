# ADR-0003: MCP SDK

## Status

Proposed

## Decision

Use the official Python MCP SDK (`mcp`) as the MCP server implementation, pinned in `pyproject.toml` (`mcp>=1.0.0,<2`). Initial transport is local stdio for OpenCode integration; HTTP transport may be added later if the installed OpenCode version and MCP SDK support it.

## Rationale

The architecture and component specifications mandate the official Python MCP SDK with pinned versions and contract tests. OpenCode connects to UVIE as an MCP client; UVIE is an MCP server exposing the seven approved tools.

## Consequences

- MCP tool schemas (`uvie_analyze_image`, `uvie_analyze_video`, `uvie_extract_colors`, `uvie_analyze_layout`, `uvie_read_document`, `uvie_compare_images`, `uvie_visual_question`) are public interfaces and versioned.
- Tool discovery and invocation tests are required (MCP contract passes).
- MCP SDK must not leak vendor model logic into tool schemas.
