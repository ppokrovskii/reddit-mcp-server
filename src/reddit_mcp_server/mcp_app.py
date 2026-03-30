from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

import httpx
from mcp.server.fastmcp import FastMCP
from pydantic import ValidationError

from reddit_mcp_server.config import Settings
from reddit_mcp_server.errors import AppError, ErrorCode
from reddit_mcp_server.models import (
    CommentSort,
    CreateCommentInput,
    CreatePostInput,
    Envelope,
    GetCommentsInput,
    PostKind,
    SearchPostsInput,
    SearchSort,
    SearchTime,
)
from reddit_mcp_server.oauth import InMemoryTokenStore, RedditOAuthClient
from reddit_mcp_server.reddit_client import RedditApiClient
from reddit_mcp_server.services import RedditService

Handler = Callable[[], Awaitable[dict[str, Any]]]


def _envelope_error(code: ErrorCode, message: str) -> dict[str, Any]:
    return Envelope(ok=False, error={"code": code, "message": message}).model_dump()


async def _execute(handler: Handler) -> dict[str, Any]:
    try:
        data = await handler()
        return Envelope(ok=True, data=data).model_dump()
    except AppError as err:
        return Envelope(ok=False, error=err.to_dict()).model_dump()
    except Exception as err:  # pragma: no cover
        return _envelope_error(ErrorCode.INTERNAL_ERROR, str(err))


def build_reddit_service(settings: Settings) -> RedditService:
    http_client = httpx.AsyncClient()
    token_store = InMemoryTokenStore()
    oauth_client = RedditOAuthClient(settings=settings, http_client=http_client)
    api_client = RedditApiClient(settings=settings, http_client=http_client)
    return RedditService(
        api_client=api_client,
        oauth_client=oauth_client,
        token_store=token_store,
        settings=settings,
    )


def build_mcp_server(service: RedditService, settings: Settings) -> FastMCP:
    mcp = FastMCP(
        "reddit-mcp-server",
        host=settings.mcp_host,
        port=settings.mcp_port,
        mount_path=settings.mcp_mount_path,
        sse_path="/sse",
        message_path="/messages/",
        streamable_http_path="/mcp",
    )

    @mcp.tool(name="reddit.oauth_authorize")
    async def oauth_authorize() -> dict[str, Any]:
        return await _execute(service.build_authorize_url)

    @mcp.tool(name="reddit.oauth_complete")
    async def oauth_complete(code: str, state: str) -> dict[str, Any]:
        return await _execute(lambda: service.complete_oauth(code=code, state=state))

    @mcp.tool(name="reddit.oauth_refresh")
    async def oauth_refresh(session_id: str) -> dict[str, Any]:
        return await _execute(lambda: service.refresh_token(session_id))

    @mcp.tool(name="reddit.search_posts")
    async def search_posts(
        query: str,
        subreddit: str | None = None,
        sort: SearchSort = "relevance",
        time: SearchTime = "all",
        type: str | None = None,
        limit: int = 25,
        after: str | None = None,
        session_id: str | None = None,
    ) -> dict[str, Any]:
        try:
            payload = SearchPostsInput(
                query=query,
                subreddit=subreddit,
                sort=sort,
                time=time,
                type=type,
                limit=limit,
                after=after,
                session_id=session_id,
            )
        except ValidationError as err:
            return _envelope_error(ErrorCode.VALIDATION_ERROR, str(err))
        return await _execute(lambda: service.search_posts(payload))

    @mcp.tool(name="reddit.get_comments")
    async def get_comments(
        post_id: str,
        subreddit: str,
        comment_id: str | None = None,
        sort: CommentSort = "confidence",
        depth: int = 6,
        limit: int = 25,
        context: int = 3,
        session_id: str | None = None,
    ) -> dict[str, Any]:
        try:
            payload = GetCommentsInput(
                post_id=post_id,
                subreddit=subreddit,
                comment_id=comment_id,
                sort=sort,
                depth=depth,
                limit=limit,
                context=context,
                session_id=session_id,
            )
        except ValidationError as err:
            return _envelope_error(ErrorCode.VALIDATION_ERROR, str(err))
        return await _execute(lambda: service.get_comments(payload))

    @mcp.tool(name="reddit.create_post")
    async def create_post(
        session_id: str,
        subreddit: str,
        title: str,
        kind: PostKind = "self",
        body: str | None = None,
        url: str | None = None,
        nsfw: bool = False,
        spoiler: bool = False,
        sendreplies: bool = True,
        confirm_automated_action: bool = False,
    ) -> dict[str, Any]:
        try:
            payload = CreatePostInput(
                session_id=session_id,
                confirm_automated_action=confirm_automated_action,
                subreddit=subreddit,
                title=title,
                kind=kind,
                body=body,
                url=url,
                nsfw=nsfw,
                spoiler=spoiler,
                sendreplies=sendreplies,
            )
        except ValidationError as err:
            return _envelope_error(ErrorCode.VALIDATION_ERROR, str(err))
        return await _execute(lambda: service.create_post(payload))

    @mcp.tool(name="reddit.create_comment")
    async def create_comment(
        session_id: str,
        parent_id: str,
        body: str,
        confirm_automated_action: bool = False,
    ) -> dict[str, Any]:
        try:
            payload = CreateCommentInput(
                session_id=session_id,
                confirm_automated_action=confirm_automated_action,
                parent_id=parent_id,
                body=body,
            )
        except ValidationError as err:
            return _envelope_error(ErrorCode.VALIDATION_ERROR, str(err))
        return await _execute(lambda: service.create_comment(payload))

    return mcp
