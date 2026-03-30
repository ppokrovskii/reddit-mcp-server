from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from reddit_mcp_server.config import get_settings
from reddit_mcp_server.mcp_app import build_mcp_server, build_reddit_service


def _server() -> FastMCP:
    settings = get_settings()
    service = build_reddit_service(settings)
    return build_mcp_server(service, settings)


def run_stdio() -> None:
    _server().run(transport="stdio")


def run_http() -> None:
    # The FastMCP "sse" transport exposes HTTP + SSE endpoints.
    _server().run(transport="sse")
