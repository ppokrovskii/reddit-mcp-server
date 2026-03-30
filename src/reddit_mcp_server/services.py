from __future__ import annotations

from typing import Any

from reddit_mcp_server.config import Settings
from reddit_mcp_server.errors import AppError, ErrorCode
from reddit_mcp_server.models import (
    CreateCommentInput,
    CreatePostInput,
    GetCommentsInput,
    SearchPostsInput,
)
from reddit_mcp_server.oauth import RedditOAuthClient, TokenStore, UserSession
from reddit_mcp_server.reddit_client import RedditApiClient


def _require_prefix(value: str, allowed: tuple[str, ...], field_name: str) -> None:
    if not any(value.startswith(prefix) for prefix in allowed):
        raise AppError(
            ErrorCode.VALIDATION_ERROR,
            f"{field_name} must start with one of {', '.join(allowed)}",
        )


class RedditService:
    def __init__(
        self,
        api_client: RedditApiClient,
        oauth_client: RedditOAuthClient,
        token_store: TokenStore,
        settings: Settings,
    ) -> None:
        self._api_client = api_client
        self._oauth_client = oauth_client
        self._token_store = token_store
        self._settings = settings

    async def build_authorize_url(self) -> dict[str, str]:
        auth_url, state = await self._oauth_client.create_authorize_url(
            scopes=["identity", "read", "submit"]
        )
        await self._token_store.save_state(state)
        return {"authorize_url": auth_url, "state": state}

    async def complete_oauth(self, code: str, state: str) -> dict[str, str]:
        if not await self._token_store.use_state(state):
            raise AppError(ErrorCode.VALIDATION_ERROR, "Invalid or expired OAuth state")
        token = await self._oauth_client.exchange_code(code)
        session = UserSession(session_id=state, token=token)
        await self._token_store.save(session)
        return {"session_id": session.session_id, "scope": token.scope}

    async def refresh_token(self, session_id: str) -> dict[str, str]:
        session = await self._require_session(session_id)
        if not session.token.refresh_token:
            raise AppError(ErrorCode.AUTH_REQUIRED, "Refresh token is missing for this session")
        refreshed = await self._oauth_client.refresh(session.token.refresh_token)
        await self._token_store.save(UserSession(session_id=session_id, token=refreshed))
        return {"session_id": session_id, "scope": refreshed.scope}

    async def search_posts(self, request: SearchPostsInput) -> dict[str, Any]:
        token = await self._get_access_token(request.session_id, require_auth=False)
        payload = await self._api_client.search_posts(
            params={
                "subreddit": request.subreddit,
                "q": request.query,
                "sort": request.sort,
                "t": request.time,
                "type": request.type,
                "limit": request.limit,
                "after": request.after,
            },
            access_token=token,
        )
        return {"items": payload, "paging": {"after": request.after}}

    async def get_comments(self, request: GetCommentsInput) -> dict[str, Any]:
        _require_prefix(request.post_id, ("t3_",), "post_id")
        if request.comment_id:
            _require_prefix(request.comment_id, ("t1_",), "comment_id")

        token = await self._get_access_token(request.session_id, require_auth=False)
        payload = await self._api_client.get_comments(
            subreddit=request.subreddit,
            article=request.post_id.removeprefix("t3_"),
            params={
                "comment": request.comment_id.removeprefix("t1_") if request.comment_id else None,
                "sort": request.sort,
                "depth": request.depth,
                "limit": request.limit,
                "context": request.context,
            },
            access_token=token,
        )
        return {"thread": payload}

    async def create_post(self, request: CreatePostInput) -> dict[str, Any]:
        self._assert_write_confirmation(request.confirm_automated_action)
        token = await self._get_access_token(request.session_id, require_auth=True)
        if token is None:  # pragma: no cover
            raise AppError(ErrorCode.AUTH_REQUIRED, "session_id is required for write operations")
        enriched_body = self._with_disclosure(request.body) if request.body else request.body
        payload = await self._api_client.create_post(
            payload={
                "api_type": "json",
                "sr": request.subreddit,
                "title": request.title,
                "kind": request.kind,
                "text": enriched_body,
                "url": request.url,
                "nsfw": str(request.nsfw).lower(),
                "spoiler": str(request.spoiler).lower(),
                "sendreplies": str(request.sendreplies).lower(),
            },
            access_token=token,
        )
        return {"result": payload}

    async def create_comment(self, request: CreateCommentInput) -> dict[str, Any]:
        _require_prefix(request.parent_id, ("t1_", "t3_"), "parent_id")
        self._assert_write_confirmation(request.confirm_automated_action)
        token = await self._get_access_token(request.session_id, require_auth=True)
        if token is None:  # pragma: no cover
            raise AppError(ErrorCode.AUTH_REQUIRED, "session_id is required for write operations")
        enriched_body = self._with_disclosure(request.body)
        payload = await self._api_client.create_comment(
            payload={"api_type": "json", "thing_id": request.parent_id, "text": enriched_body},
            access_token=token,
        )
        return {"result": payload}

    def _assert_write_confirmation(self, confirmed: bool) -> None:
        if self._settings.write_require_confirmation and not confirmed:
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                "confirm_automated_action=true is required for write operations",
            )

    def _with_disclosure(self, text: str) -> str:
        if not self._settings.automation_disclosure_enabled:
            return text
        disclosure = self._settings.automation_disclosure_text.strip()
        if not disclosure:
            return text
        if text.endswith(disclosure):
            return text
        return f"{text} {disclosure}".strip()

    async def _require_session(self, session_id: str) -> UserSession:
        session = await self._token_store.get(session_id)
        if session is None:
            raise AppError(
                ErrorCode.AUTH_REQUIRED,
                "Session not found. Complete OAuth login first.",
            )
        return session

    async def _get_access_token(self, session_id: str | None, require_auth: bool) -> str | None:
        if not session_id:
            if require_auth:
                raise AppError(
                    ErrorCode.AUTH_REQUIRED,
                    "session_id is required for write operations",
                )
            return None
        session = await self._require_session(session_id)
        return session.token.access_token
