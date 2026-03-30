from __future__ import annotations

from collections.abc import AsyncGenerator
from urllib.parse import parse_qs

import httpx
import pytest
import pytest_asyncio
import respx

from reddit_mcp_server.config import Settings
from reddit_mcp_server.errors import AppError, ErrorCode
from reddit_mcp_server.models import (
    CreateCommentInput,
    CreatePostInput,
    GetCommentsInput,
    SearchPostsInput,
)
from reddit_mcp_server.oauth import InMemoryTokenStore, RedditOAuthClient
from reddit_mcp_server.reddit_client import RedditApiClient
from reddit_mcp_server.services import RedditService


@pytest.fixture
def settings() -> Settings:
    return Settings(
        REDDIT_CLIENT_ID="client-id",
        REDDIT_CLIENT_SECRET="client-secret",
        REDDIT_REDIRECT_URI="http://localhost:8080/auth/reddit/callback",
        REDDIT_USER_AGENT="python:test:v0.1.0 (by /u/test)",
    )


@pytest_asyncio.fixture
async def service(settings: Settings) -> AsyncGenerator[RedditService, None]:
    async with httpx.AsyncClient() as client:
        oauth_client = RedditOAuthClient(settings=settings, http_client=client)
        api_client = RedditApiClient(settings=settings, http_client=client)
        store = InMemoryTokenStore()
        yield RedditService(
            api_client=api_client,
            oauth_client=oauth_client,
            token_store=store,
            settings=settings,
        )


@pytest.mark.asyncio
@respx.mock
async def test_oauth_authorize_and_complete_positive(
    service: RedditService,
    settings: Settings,
) -> None:
    token_route = respx.post(settings.oauth_token_url).mock(
        return_value=httpx.Response(
            200,
            json={
                "access_token": "access-1",
                "token_type": "bearer",
                "expires_in": 3600,
                "refresh_token": "refresh-1",
                "scope": "identity read submit",
            },
        )
    )
    auth = await service.build_authorize_url()
    completed = await service.complete_oauth(code="code-1", state=auth["state"])
    assert completed["session_id"] == auth["state"]
    assert "submit" in completed["scope"]
    assert token_route.called


@pytest.mark.asyncio
async def test_oauth_complete_rejects_unknown_state(service: RedditService) -> None:
    with pytest.raises(AppError) as err:
        await service.complete_oauth(code="code-1", state="missing-state")
    assert err.value.code == ErrorCode.VALIDATION_ERROR


@pytest.mark.asyncio
@respx.mock
async def test_search_posts_positive(service: RedditService, settings: Settings) -> None:
    respx.get(f"{settings.reddit_api_base_url}/search").mock(
        return_value=httpx.Response(
            200,
            json={"data": {"children": [{"data": {"id": "abc"}}]}},
            headers={
                "content-type": "application/json",
                "X-Ratelimit-Used": "1",
                "X-Ratelimit-Remaining": "59",
                "X-Ratelimit-Reset": "60",
            },
        )
    )
    result = await service.search_posts(SearchPostsInput(query="mcp", limit=10))
    assert result["items"]["data"]["children"][0]["data"]["id"] == "abc"
    assert result["items"]["_rate_limit"]["remaining"] == 59.0


@pytest.mark.asyncio
@respx.mock
async def test_search_posts_rate_limited_negative(
    service: RedditService,
    settings: Settings,
) -> None:
    respx.get(f"{settings.reddit_api_base_url}/search").mock(return_value=httpx.Response(429))
    with pytest.raises(AppError) as err:
        await service.search_posts(SearchPostsInput(query="mcp"))
    assert err.value.code == ErrorCode.RATE_LIMITED


@pytest.mark.asyncio
@respx.mock
async def test_get_comments_positive(service: RedditService, settings: Settings) -> None:
    respx.get(f"{settings.reddit_api_base_url}/r/python/comments/abc123").mock(
        return_value=httpx.Response(
            200,
            json={"data": {"children": [{"kind": "t1"}]}},
            headers={"content-type": "application/json"},
        )
    )
    result = await service.get_comments(GetCommentsInput(post_id="t3_abc123", subreddit="python"))
    assert result["thread"]["data"]["children"][0]["kind"] == "t1"


@pytest.mark.asyncio
async def test_get_comments_invalid_post_id_negative(service: RedditService) -> None:
    with pytest.raises(AppError) as err:
        await service.get_comments(GetCommentsInput(post_id="abc123", subreddit="python"))
    assert err.value.code == ErrorCode.VALIDATION_ERROR


@pytest.mark.asyncio
@respx.mock
async def test_create_post_positive(service: RedditService, settings: Settings) -> None:
    token_route = respx.post(settings.oauth_token_url).mock(
        return_value=httpx.Response(
            200,
            json={
                "access_token": "write-token",
                "token_type": "bearer",
                "expires_in": 3600,
                "refresh_token": "refresh-1",
                "scope": "identity read submit",
            },
        )
    )
    submit_route = respx.post(f"{settings.reddit_api_base_url}/api/submit").mock(
        return_value=httpx.Response(
            200,
            json={"json": {"data": {"id": "t3_new"}}},
            headers={"content-type": "application/json"},
        )
    )
    auth = await service.build_authorize_url()
    oauth_complete = await service.complete_oauth(code="code-2", state=auth["state"])
    result = await service.create_post(
        CreatePostInput(
            session_id=oauth_complete["session_id"],
            confirm_automated_action=True,
            subreddit="python",
            title="MCP ship",
            kind="self",
            body="Hello reddit",
        )
    )
    assert submit_route.calls.last is not None
    sent_form = parse_qs(submit_route.calls.last.request.content.decode())
    assert sent_form["text"][0].endswith("Built with AI, shared with care.")
    assert result["result"]["json"]["data"]["id"] == "t3_new"
    assert token_route.called
    assert submit_route.called


@pytest.mark.asyncio
async def test_create_post_missing_session_negative(service: RedditService) -> None:
    with pytest.raises(AppError) as err:
        await service.create_post(
            CreatePostInput(
                session_id="missing",
                confirm_automated_action=True,
                subreddit="python",
                title="MCP ship",
                kind="self",
                body="Hello reddit",
            )
        )
    assert err.value.code == ErrorCode.AUTH_REQUIRED


@pytest.mark.asyncio
@respx.mock
async def test_create_comment_positive(service: RedditService, settings: Settings) -> None:
    respx.post(settings.oauth_token_url).mock(
        return_value=httpx.Response(
            200,
            json={
                "access_token": "write-token",
                "token_type": "bearer",
                "expires_in": 3600,
                "refresh_token": "refresh-1",
                "scope": "identity read submit",
            },
        )
    )
    comment_route = respx.post(f"{settings.reddit_api_base_url}/api/comment").mock(
        return_value=httpx.Response(
            200,
            json={"json": {"data": {"things": [{"data": {"id": "t1_new"}}]}}},
            headers={"content-type": "application/json"},
        )
    )
    auth = await service.build_authorize_url()
    oauth_complete = await service.complete_oauth(code="code-3", state=auth["state"])
    result = await service.create_comment(
        CreateCommentInput(
            session_id=oauth_complete["session_id"],
            confirm_automated_action=True,
            parent_id="t3_abc123",
            body="great post",
        )
    )
    assert comment_route.calls.last is not None
    sent_form = parse_qs(comment_route.calls.last.request.content.decode())
    assert sent_form["text"][0].endswith("Built with AI, shared with care.")
    assert result["result"]["json"]["data"]["things"][0]["data"]["id"] == "t1_new"
    assert comment_route.called


@pytest.mark.asyncio
async def test_create_comment_invalid_parent_negative(service: RedditService) -> None:
    with pytest.raises(AppError) as err:
        await service.create_comment(
            CreateCommentInput(
                session_id="session-id",
                confirm_automated_action=True,
                parent_id="bad_parent",
                body="text",
            )
        )
    assert err.value.code == ErrorCode.VALIDATION_ERROR


@pytest.mark.asyncio
async def test_create_comment_requires_confirmation_negative(service: RedditService) -> None:
    with pytest.raises(AppError) as err:
        await service.create_comment(
            CreateCommentInput(
                session_id="session-id",
                confirm_automated_action=False,
                parent_id="t3_abc123",
                body="text",
            )
        )
    assert err.value.code == ErrorCode.VALIDATION_ERROR


@pytest.mark.asyncio
@respx.mock
async def test_disclosure_not_duplicated_positive(
    service: RedditService,
    settings: Settings,
) -> None:
    respx.post(settings.oauth_token_url).mock(
        return_value=httpx.Response(
            200,
            json={
                "access_token": "write-token",
                "token_type": "bearer",
                "expires_in": 3600,
                "refresh_token": "refresh-1",
                "scope": "identity read submit",
            },
        )
    )
    comment_route = respx.post(f"{settings.reddit_api_base_url}/api/comment").mock(
        return_value=httpx.Response(
            200,
            json={"json": {"data": {"things": [{"data": {"id": "t1_new"}}]}}},
            headers={"content-type": "application/json"},
        )
    )
    auth = await service.build_authorize_url()
    oauth_complete = await service.complete_oauth(code="code-4", state=auth["state"])
    await service.create_comment(
        CreateCommentInput(
            session_id=oauth_complete["session_id"],
            confirm_automated_action=True,
            parent_id="t3_abc123",
            body="great post Built with AI, shared with care.",
        )
    )
    assert comment_route.calls.last is not None
    sent_form = parse_qs(comment_route.calls.last.request.content.decode())
    assert sent_form["text"][0].count("Built with AI, shared with care.") == 1
