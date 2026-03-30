from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator

SearchSort = Literal["relevance", "hot", "top", "new", "comments"]
SearchTime = Literal["hour", "day", "week", "month", "year", "all"]
CommentSort = Literal["confidence", "top", "new", "controversial", "old", "random", "qa", "live"]
PostKind = Literal["self", "link"]


class SearchPostsInput(BaseModel):
    query: str = Field(min_length=1, max_length=512)
    subreddit: str | None = None
    sort: SearchSort = "relevance"
    time: SearchTime = "all"
    type: str | None = None
    limit: int = Field(default=25, ge=1, le=100)
    after: str | None = None
    session_id: str | None = None


class GetCommentsInput(BaseModel):
    post_id: str
    subreddit: str
    comment_id: str | None = None
    sort: CommentSort = "confidence"
    depth: int = Field(default=6, ge=0, le=8)
    limit: int = Field(default=25, ge=1, le=100)
    context: int = Field(default=3, ge=0, le=50)
    session_id: str | None = None


class CreatePostInput(BaseModel):
    session_id: str
    confirm_automated_action: bool = False
    subreddit: str
    title: str = Field(min_length=1, max_length=300)
    kind: PostKind = "self"
    body: str | None = None
    url: str | None = None
    nsfw: bool = False
    spoiler: bool = False
    sendreplies: bool = True

    @model_validator(mode="after")
    def validate_kind_payload(self) -> CreatePostInput:
        if self.kind == "self" and not self.body:
            raise ValueError("body is required when kind=self")
        if self.kind == "link" and not self.url:
            raise ValueError("url is required when kind=link")
        return self


class CreateCommentInput(BaseModel):
    session_id: str
    confirm_automated_action: bool = False
    parent_id: str
    body: str = Field(min_length=1)


class OAuthCallbackInput(BaseModel):
    code: str
    state: str


class OAuthToken(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    refresh_token: str | None = None
    scope: str = ""


class Envelope(BaseModel):
    ok: bool
    data: dict[str, Any] | None = None
    error: dict[str, Any] | None = None
    meta: dict[str, Any] = Field(default_factory=dict)


class RateLimitState(BaseModel):
    used: float | None = None
    remaining: float | None = None
    reset_seconds: float | None = None

    @field_validator("used", "remaining", "reset_seconds", mode="before")
    @classmethod
    def parse_float_header(cls, value: Any) -> float | None:
        if value is None or value == "":
            return None
        return float(value)
