from __future__ import annotations

import secrets
from dataclasses import dataclass
from typing import Protocol
from urllib.parse import urlencode

import httpx

from reddit_mcp_server.config import Settings
from reddit_mcp_server.errors import AppError, ErrorCode
from reddit_mcp_server.models import OAuthToken


@dataclass(slots=True)
class UserSession:
    session_id: str
    token: OAuthToken


class TokenStore(Protocol):
    async def save(self, session: UserSession) -> None: ...
    async def get(self, session_id: str) -> UserSession | None: ...
    async def save_state(self, state: str) -> None: ...
    async def use_state(self, state: str) -> bool: ...


class InMemoryTokenStore:
    def __init__(self) -> None:
        self._sessions: dict[str, UserSession] = {}
        self._states: set[str] = set()

    async def save(self, session: UserSession) -> None:
        self._sessions[session.session_id] = session

    async def get(self, session_id: str) -> UserSession | None:
        return self._sessions.get(session_id)

    async def save_state(self, state: str) -> None:
        self._states.add(state)

    async def use_state(self, state: str) -> bool:
        if state not in self._states:
            return False
        self._states.remove(state)
        return True


class RedditOAuthClient:
    def __init__(self, settings: Settings, http_client: httpx.AsyncClient) -> None:
        self._settings = settings
        self._http_client = http_client

    async def create_authorize_url(self, scopes: list[str]) -> tuple[str, str]:
        state = secrets.token_urlsafe(24)
        params = {
            "client_id": self._settings.reddit_client_id,
            "response_type": "code",
            "state": state,
            "redirect_uri": self._settings.reddit_redirect_uri,
            "duration": "permanent",
            "scope": " ".join(scopes),
        }
        return f"{self._settings.oauth_authorize_url}?{urlencode(params)}", state

    async def exchange_code(self, code: str) -> OAuthToken:
        response = await self._http_client.post(
            self._settings.oauth_token_url,
            data={
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": self._settings.reddit_redirect_uri,
            },
            auth=(self._settings.reddit_client_id, self._settings.reddit_client_secret),
            headers={"User-Agent": self._settings.reddit_user_agent},
        )
        if response.status_code >= 400:
            raise AppError(ErrorCode.AUTH_EXPIRED, "Failed to exchange OAuth code")
        return OAuthToken.model_validate(response.json())

    async def refresh(self, refresh_token: str) -> OAuthToken:
        response = await self._http_client.post(
            self._settings.oauth_token_url,
            data={"grant_type": "refresh_token", "refresh_token": refresh_token},
            auth=(self._settings.reddit_client_id, self._settings.reddit_client_secret),
            headers={"User-Agent": self._settings.reddit_user_agent},
        )
        if response.status_code >= 400:
            raise AppError(ErrorCode.AUTH_EXPIRED, "Failed to refresh OAuth token")
        data = response.json()
        if "refresh_token" not in data:
            data["refresh_token"] = refresh_token
        return OAuthToken.model_validate(data)
