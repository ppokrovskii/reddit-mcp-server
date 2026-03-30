# Requirements

## Product Goal
Build an MCP server that enables AI agents (for example Cursor and Claude) to safely use Reddit for:
- searching posts,
- reading post comments,
- creating posts,
- creating comments.

## Users
- **Primary:** developers using AI coding agents with MCP support.
- **Secondary:** power users automating Reddit workflows through compatible agent clients.

## Functional Requirements
- Expose MCP tools for:
  - searching Reddit posts by query and supported filters (`sort`, `time`, `subreddit`, `type`, `limit`, `after`),
  - fetching comments for a post using Reddit comment-tree semantics (`post`, optional focal `comment`, `depth`, `limit`, `sort`),
  - creating a new post in a target subreddit,
  - creating a comment on an existing post or comment.
- Return normalized, predictable JSON responses with stable field names.
- Validate all tool inputs and return actionable error messages.
- Support OAuth-authenticated operations with explicit scopes:
  - `read` for search and comment reads,
  - `submit` for posting and comment creation.
- Support optional unauthenticated reads only where Reddit allows public access.
- Implement rate-limit-aware behavior and graceful retries for transient Reddit API failures.
- Enforce Reddit "thing" ID handling for parent/target objects (`t1_` comments, `t3_` posts, `t5_` subreddits).

## Non-Functional Requirements
- **Reliability:** no silent failures; all errors are typed and logged.
- **Security:** OAuth tokens never logged; secrets loaded only from environment or secure secret store.
- **Performance:** p95 read operations under 2s under normal API conditions.
- **Observability:** structured logs, request IDs, and per-tool metrics.
- **Maintainability:** modular adapter/service/tool layering and clear interfaces.
- **API Hygiene:** always send a unique, descriptive `User-Agent`.
- **Tooling:** use `uv` for dependency, lockfile, and command execution workflow.

## Compliance and Safety
- Respect Reddit API Terms of Service and per-endpoint rate limits.
- Track and honor Reddit rate-limit headers (`X-Ratelimit-Used`, `X-Ratelimit-Remaining`, `X-Ratelimit-Reset`).
- Avoid storing unnecessary user content; keep data retention minimal.
- Require explicit confirmation for automated write actions.
- Add a short, configurable automation disclosure suffix on write content by default.

## Out of Scope (v1)
- Content-safety checks before write actions (basic policy guardrails, profanity/spam filters).
- Full moderator workflows.
- Rich media uploads.
- Multi-platform social abstraction beyond Reddit.

## Acceptance Criteria
- Agent can search posts, read comments, create post, and create comment via MCP tools.
- Write operations fail fast with clear auth errors when credentials are missing/expired.
- Write operations fail with validation error when explicit automation confirmation is not provided.
- Tool validation rejects unsupported enum values (for example invalid `sort`/`time` combinations).
- Rate-limit state is surfaced in logs/metrics and triggers backoff before hard failures.
- Extensive integration tests validate the full service end-to-end with only external APIs mocked, including positive and negative scenarios.
- Docs in `docs/` describe API contract and architecture decisions.
