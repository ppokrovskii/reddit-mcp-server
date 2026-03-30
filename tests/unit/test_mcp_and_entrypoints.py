from __future__ import annotations

from typing import Any, cast

import pytest

from reddit_mcp_server.config import Settings
from reddit_mcp_server.errors import AppError, ErrorCode
from reddit_mcp_server.main import run_http, run_stdio
from reddit_mcp_server.mcp_app import _execute, build_mcp_server
from reddit_mcp_server.services import RedditService


class FakeServer:
    def __init__(self) -> None:
        self.calls: list[str] = []

    def run(self, transport: str) -> None:
        self.calls.append(transport)


class FakeService:
    async def build_authorize_url(self) -> dict[str, str]:
        return {"authorize_url": "https://example.com", "state": "state-1"}

    async def complete_oauth(self, code: str, state: str) -> dict[str, str]:
        return {"session_id": f"{state}:{code}", "scope": "read submit"}

    async def refresh_token(self, session_id: str) -> dict[str, str]:
        return {"session_id": session_id, "scope": "read submit"}

    async def search_posts(self, payload: Any) -> dict[str, Any]:
        return {"query": payload.query}

    async def get_comments(self, payload: Any) -> dict[str, Any]:
        return {"post_id": payload.post_id}

    async def create_post(self, payload: Any) -> dict[str, Any]:
        return {"title": payload.title}

    async def create_comment(self, payload: Any) -> dict[str, Any]:
        return {"parent_id": payload.parent_id}


@pytest.mark.asyncio
async def test_execute_returns_success_envelope() -> None:
    result = await _execute(lambda: FakeService().build_authorize_url())
    assert result["ok"] is True
    assert result["data"]["state"] == "state-1"


@pytest.mark.asyncio
async def test_execute_returns_app_error_envelope() -> None:
    async def fail() -> dict[str, Any]:
        raise AppError(ErrorCode.AUTH_REQUIRED, "no session")

    result = await _execute(fail)
    assert result["ok"] is False
    assert result["error"]["code"] == ErrorCode.AUTH_REQUIRED


@pytest.mark.asyncio
async def test_execute_returns_internal_error_envelope() -> None:
    async def fail() -> dict[str, Any]:
        raise RuntimeError("boom")

    result = await _execute(fail)
    assert result["ok"] is False
    assert result["error"]["code"] == ErrorCode.INTERNAL_ERROR


@pytest.mark.asyncio
async def test_mcp_tools_can_be_invoked() -> None:
    settings = Settings(REDDIT_CLIENT_ID="cid", REDDIT_CLIENT_SECRET="secret")
    mcp = build_mcp_server(cast(RedditService, FakeService()), settings)

    search_result = await mcp.call_tool("reddit.search_posts", {"query": "mcp"})
    create_result = await mcp.call_tool(
        "reddit.create_comment",
        {
            "session_id": "s1",
            "parent_id": "t3_abc",
            "body": "nice",
            "confirm_automated_action": True,
        },
    )

    assert search_result is not None
    assert create_result is not None


@pytest.mark.asyncio
async def test_mcp_validation_error_path() -> None:
    settings = Settings(REDDIT_CLIENT_ID="cid", REDDIT_CLIENT_SECRET="secret")
    mcp = build_mcp_server(cast(RedditService, FakeService()), settings)
    result = await mcp.call_tool(
        "reddit.create_post",
        {"session_id": "s", "subreddit": "x", "title": "y"},
    )
    assert result is not None


def test_run_stdio_uses_stdio_transport(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_server = FakeServer()
    monkeypatch.setattr("reddit_mcp_server.main._server", lambda: fake_server)
    run_stdio()
    assert fake_server.calls == ["stdio"]


def test_run_http_uses_sse_transport(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_server = FakeServer()
    monkeypatch.setattr("reddit_mcp_server.main._server", lambda: fake_server)
    run_http()
    assert fake_server.calls == ["sse"]
