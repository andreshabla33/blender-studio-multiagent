"""Entry point for blender-agent — run with `python -m blender_agent` or `blender-agent`.

Usage:
    python -m blender_agent          # stdio mode (for IDEs: Windsurf, Cursor, Claude Desktop)
    python -m blender_agent --http   # HTTP mode (for BlenderAgent Studio web UI)

Environment variables:
    MCP_TRANSPORT=http               # Alternative to --http flag
    MCP_HTTP_PORT=8080               # Port for HTTP mode (default: 8080)
"""

from __future__ import annotations

import sys

from blender_agent.config.settings import get_settings
from blender_agent.logging import setup_logging
from blender_agent.mcp.server import create_mcp_server


def main() -> None:
    """Start the BlenderAgent MCP server."""
    setup_logging()

    settings = get_settings()
    mcp = create_mcp_server()

    # Determine transport: CLI flag --http takes priority, then env/settings
    use_http = "--http" in sys.argv or settings.mcp_transport == "http"

    if use_http:
        port = settings.mcp_http_port
        print(f"🚀 BlenderAgent MCP server starting on http://localhost:{port}/mcp")
        mcp.run(transport="streamable-http", host="0.0.0.0", port=port)
    else:
        # stdio mode for IDE integrations (Windsurf, Cursor, Claude Desktop)
        mcp.run()


if __name__ == "__main__":
    main()
