from __future__ import annotations

import httpx
import pytest
import respx

from reddit_mcp_server.config import Settings
from reddit_mcp_server.errors import AppError, ErrorCode
from reddit_mcp_server.oauth import RedditOAuthClient
from reddit_mcp_server.reddit_client import RedditApiClient


@pytest.fixture
def settings() -> Settings:
    return Settings(
        REDDIT_CLIENT_ID="client-id",
        REDDIT_CLIENT_SECRET="client-secret",
        REDDIT_USER_AGENT="python:test:v0.1.0 (by /u/test)",
    )


@pytest.mark.asyncio
@respx.mock
async def test_oauth_refresh_success(settings: Settings) -> None:
    respx.post(settings.oauth_token_url).mock(
        return_value=httpx.Response(
            200,
            json={
                "access_token": "a1",
                "token_type": "bearer",
                "expires_in": 3600,
                "scope": "read",
            },
        )
    )
    async with httpx.AsyncClient() as http_client:
        oauth = RedditOAuthClient(settings=settings, http_client=http_client)
        token = await oauth.refresh("refresh-1")
    assert token.refresh_token == "refresh-1"


@pytest.mark.asyncio
@respx.mock
async def test_oauth_refresh_failure(settings: Settings) -> None:
    respx.post(settings.oauth_token_url).mock(return_value=httpx.Response(400))
    async with httpx.AsyncClient() as http_client:
        oauth = RedditOAuthClient(settings=settings, http_client=http_client)
        with pytest.raises(AppError) as err:
            await oauth.refresh("refresh-1")
    assert err.value.code == ErrorCode.AUTH_EXPIRED


@pytest.mark.asyncio
@respx.mock
async def test_reddit_client_auth_and_upstream_errors(settings: Settings) -> None:
    async with httpx.AsyncClient() as http_client:
        client = RedditApiClient(settings=settings, http_client=http_client)

        respx.get(f"{settings.reddit_api_base_url}/search").mock(return_value=httpx.Response(401))
        with pytest.raises(AppError) as auth_err:
            await client.search_posts({"q": "mcp"})
        assert auth_err.value.code == ErrorCode.AUTH_EXPIRED

    async with httpx.AsyncClient() as http_client:
        client = RedditApiClient(settings=settings, http_client=http_client)
        respx.get(f"{settings.reddit_api_base_url}/search").mock(return_value=httpx.Response(500))
        with pytest.raises(AppError) as upstream_err:
            await client.search_posts({"q": "mcp"})
        assert upstream_err.value.code == ErrorCode.UPSTREAM_ERROR
