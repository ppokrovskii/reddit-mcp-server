from __future__ import annotations

from typing import Any

import httpx

from reddit_mcp_server.config import Settings
from reddit_mcp_server.errors import AppError, ErrorCode
from reddit_mcp_server.models import RateLimitState


class RedditApiClient:
    def __init__(self, settings: Settings, http_client: httpx.AsyncClient) -> None:
        self._settings = settings
        self._http_client = http_client

    async def search_posts(
        self,
        params: dict[str, Any],
        access_token: str | None = None,
    ) -> dict[str, Any]:
        subreddit = params.get("subreddit")
        route = "/search" if not subreddit else f"/r/{subreddit}/search"
        query = {k: v for k, v in params.items() if k != "subreddit" and v is not None}
        return await self._request("GET", route, query=query, access_token=access_token)

    async def get_comments(
        self, subreddit: str, article: str, params: dict[str, Any], access_token: str | None = None
    ) -> dict[str, Any]:
        route = f"/r/{subreddit}/comments/{article}"
        return await self._request("GET", route, query=params, access_token=access_token)

    async def create_post(self, payload: dict[str, Any], access_token: str) -> dict[str, Any]:
        return await self._request("POST", "/api/submit", form=payload, access_token=access_token)

    async def create_comment(self, payload: dict[str, Any], access_token: str) -> dict[str, Any]:
        return await self._request("POST", "/api/comment", form=payload, access_token=access_token)

    async def _request(
        self,
        method: str,
        route: str,
        query: dict[str, Any] | None = None,
        form: dict[str, Any] | None = None,
        access_token: str | None = None,
    ) -> dict[str, Any]:
        headers = {"User-Agent": self._settings.reddit_user_agent}
        if access_token:
            headers["Authorization"] = f"Bearer {access_token}"

        response = await self._http_client.request(
            method=method,
            url=f"{self._settings.reddit_api_base_url}{route}",
            params=query,
            data=form,
            timeout=self._settings.default_timeout_seconds,
            headers=headers,
        )
        if response.status_code == 401:
            raise AppError(ErrorCode.AUTH_EXPIRED, "Reddit OAuth token expired")
        if response.status_code == 429:
            raise AppError(ErrorCode.RATE_LIMITED, "Reddit rate limit reached", retryable=True)
        if response.status_code >= 400:
            raise AppError(
                ErrorCode.UPSTREAM_ERROR,
                f"Reddit API failed with status={response.status_code}",
                retryable=True,
            )

        payload: dict[str, Any]
        if "json" in response.headers.get("content-type", ""):
            payload = response.json()
        else:
            payload = {"raw": response.text}

        payload["_rate_limit"] = RateLimitState(
            used=response.headers.get("X-Ratelimit-Used"),
            remaining=response.headers.get("X-Ratelimit-Remaining"),
            reset_seconds=response.headers.get("X-Ratelimit-Reset"),
        ).model_dump()
        return payload
