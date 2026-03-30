import pytest
from pydantic import ValidationError

from reddit_mcp_server.models import CreateCommentInput, CreatePostInput, GetCommentsInput


def test_create_post_requires_body_for_self_kind() -> None:
    with pytest.raises(ValidationError):
        CreatePostInput(
            session_id="session",
            subreddit="python",
            title="hello",
            kind="self",
        )


def test_create_post_requires_url_for_link_kind() -> None:
    with pytest.raises(ValidationError):
        CreatePostInput(
            session_id="session",
            subreddit="python",
            title="hello",
            kind="link",
        )


def test_create_comment_requires_non_empty_body() -> None:
    with pytest.raises(ValidationError):
        CreateCommentInput(session_id="session", parent_id="t3_abc", body="")


def test_get_comments_depth_limit_validation() -> None:
    with pytest.raises(ValidationError):
        GetCommentsInput(post_id="t3_abc", subreddit="python", depth=9)


def test_write_inputs_default_confirmation_false() -> None:
    post = CreatePostInput(
        session_id="session",
        subreddit="python",
        title="hello",
        kind="self",
        body="text",
    )
    comment = CreateCommentInput(
        session_id="session",
        parent_id="t3_abc",
        body="text",
    )
    assert post.confirm_automated_action is False
    assert comment.confirm_automated_action is False
