# Solution Design

## Architecture
Use a layered design to keep MCP protocol handling separate from Reddit business logic:

1. **MCP Tool Layer**
   - Defines tool schemas and maps tool calls to use cases.
   - Performs input validation and response shaping.
2. **Application Service Layer**
   - Implements use cases: search posts, read comments, create post, create comment.
   - Handles retries, idempotency hints, and error mapping.
3. **Reddit Adapter Layer**
   - Encapsulates Reddit API client calls.
   - Manages OAuth tokens, rate limits, and endpoint-specific quirks.
4. **Cross-Cutting Layer**
   - Structured logging, metrics, tracing IDs, config, and secret management.

## MCP Tool Contract (v1)
- `reddit.search_posts`
  - mapped endpoint: `GET /r/{subreddit}/search` (or global search when subreddit not set)
  - input: `query`, optional `subreddit`, `sort` (`relevance|hot|top|new|comments`), `time` (`hour|day|week|month|year|all`), `type`, `limit`, `after`
  - output: normalized list of posts + paging cursor
- `reddit.get_comments`
  - mapped endpoint: `GET /r/{subreddit}/comments/{article}`
  - input: `post_id` (`t3_*`), optional focal `comment_id`, `sort`, `depth` (0-8), `limit`, `context`
  - output: comment tree (nested + flattened projection) with continuation hints (using `/api/morechildren` flow when needed)
- `reddit.create_post`
  - mapped endpoint: `POST /api/submit`
  - input: `subreddit`, `title` (<=300 chars), `kind` (`self|link` for v1), `body` (self posts), `url` (link posts), optional `nsfw`, `spoiler`, `sendreplies`, `confirm_automated_action`
  - output: created post id, permalink, status
- `reddit.create_comment`
  - mapped endpoint: `POST /api/comment`
  - input: `parent_id` (`t3_*` or `t1_*`), `body`, `confirm_automated_action`
  - output: created comment id, permalink, status

## Authentication and Authorization
- Use Reddit OAuth2 against `https://oauth.reddit.com` for production requests.
- Support OAuth app types as deployment profiles:
  - web app flow for multi-user hosted MCP server,
  - script app flow only for single-account automation.
- Read operations may run without user tokens where Reddit allows public access.
- Enforce least-privilege scopes from `GET /api/v1/scopes`:
  - `read` for read tools,
  - `submit` for write tools.
- Write operations require valid scoped access token; reject otherwise with explicit error code.
- Store secrets in env vars or secret manager; never commit credentials.

## Error Handling Strategy
- Convert external errors to stable internal error types:
  - `AUTH_REQUIRED`, `AUTH_EXPIRED`, `RATE_LIMITED`, `VALIDATION_ERROR`, `UPSTREAM_ERROR`.
- Include retry hints for recoverable errors.
- Keep user-facing errors concise while logging full context server-side.
- Use configurable throttling with a conservative default budget aligned to published OAuth guidance (60 requests/minute per client) and dynamically adjust using returned rate-limit headers.
- Enforce automated-write confirmation and return `VALIDATION_ERROR` when confirmation is missing.

## Observability
- Structured logs: `tool_name`, `request_id`, `duration_ms`, `outcome`.
- Metrics: request count, error rate by type, p95 latency by tool.
- Capture and emit Reddit rate-limit headers (`X-Ratelimit-Used`, `X-Ratelimit-Remaining`, `X-Ratelimit-Reset`) per request.
- Optional traces for slow-path diagnostics.

## Testing Strategy
- Unit tests for validation, mapping, and service orchestration.
- Extensive integration tests that exercise full service behavior with only external APIs mocked (Reddit/OAuth), covering positive and negative flows.
- Contract tests to ensure MCP tool schemas and response shapes remain stable.
- CI should block merges on failing tests and lint checks.

## Deployment Notes
- Container-first deployment with 12-factor config.
- Health endpoint for readiness/liveness.
- Version tool contracts with semver and changelog entries for breaking changes.
- Send a unique and descriptive `User-Agent` string on all Reddit requests (include app id + version + operator contact).
- Standardize local and CI workflows on `uv` (`uv sync`, `uv run ...`) to keep dependency and runtime behavior consistent.
- Keep write disclosure policy configurable via env vars: `WRITE_REQUIRE_CONFIRMATION`, `AUTOMATION_DISCLOSURE_ENABLED`, `AUTOMATION_DISCLOSURE_TEXT`.
