# reddit-mcp-server

Python MCP server for Reddit APIs with:
- read tools (`search_posts`, `get_comments`)
- write tools (`create_post`, `create_comment`)
- multi-user OAuth web flow
- stdio and HTTP/SSE transports

## Tech stack
- Python 3.12+
- `uv` for dependency management and lockfile
- MCP Python SDK (`FastMCP`)
- FastAPI-compatible SSE transport via FastMCP
- `pytest`, `respx`, `ruff`, `mypy`, `pre-commit`

## Quickstart
1. Install dependencies:
   - `uv sync --dev`
2. Copy env file:
   - `cp .env.example .env`
3. Set Reddit OAuth values in `.env`:
   - `REDDIT_CLIENT_ID`
   - `REDDIT_CLIENT_SECRET`
   - `REDDIT_REDIRECT_URI`
   - `REDDIT_USER_AGENT`
   - `WRITE_REQUIRE_CONFIRMATION` (default `true`)
   - `AUTOMATION_DISCLOSURE_ENABLED` (default `true`)
   - `AUTOMATION_DISCLOSURE_TEXT` (default `Built with AI, shared with care.`)

## Run with Docker (recommended local onboarding)
### Prerequisites
- Docker Desktop (or Docker Engine + Compose plugin)

### 1) Clone and configure
- Clone repo and move into it.
- Copy env file:
  - `cp .env.example .env`
- Fill required Reddit credentials in `.env`:
  - `REDDIT_CLIENT_ID`
  - `REDDIT_CLIENT_SECRET`
  - `REDDIT_REDIRECT_URI`
  - `REDDIT_USER_AGENT`

### 2) Start with Docker Compose
- `docker compose up --build`
- This runs HTTP/SSE MCP server on `http://localhost:${MCP_PORT:-8000}`.

### 3) Verify the server is up
- Check logs:
  - `docker compose logs -f reddit-mcp-server`
- Quick endpoint check:
  - `curl -i http://localhost:${MCP_PORT:-8000}/messages/`
- A `400` or `405` response is expected for GET and indicates the MCP message endpoint is reachable.

### Optional: run without Compose
- Build image:
  - `docker build -t reddit-mcp-server:local .`
- Run container:
  - `docker run --rm -p 8000:8000 --env-file .env -e MCP_HOST=0.0.0.0 -e MCP_PORT=8000 reddit-mcp-server:local`

## Create Reddit app (OAuth)
When creating the Reddit app at `https://www.reddit.com/prefs/apps`:
- `name`: any unique name (example: `reddit-mcp`)
- `type`: `web app`
- `description`: short summary of MCP usage (search/read/create via AI agents)
- `about url`: your repo or product URL
- `redirect uri`: must exactly match `REDDIT_REDIRECT_URI`
  - local example: `http://localhost:8080/auth/reddit/callback`
  - prod example: `https://your-domain.com/auth/reddit/callback`

After creation, copy:
- `client ID` -> `REDDIT_CLIENT_ID`
- `client secret` -> `REDDIT_CLIENT_SECRET`

### If app creation shows Responsible Builder Policy message
If Reddit blocks creation and shows:
`In order to create an application or use our API ... Responsible Builder Policy`

Do this:
1. Review and accept policy requirements: `https://support.reddithelp.com/hc/en-us/articles/42728983564564-Responsible-Builder-Policy`
2. Ensure account is in good standing (email verified, no policy violations).
3. Retry app creation after policy acknowledgement.
4. If still blocked, open a Reddit developer support ticket and include your intended app use case.

## Run
- Stdio transport:
  - `uv run reddit-mcp-stdio`
- HTTP/SSE transport:
  - `uv run reddit-mcp-http`
  - Defaults to `127.0.0.1:8000` with SSE path `/sse`

## OAuth flow
Use MCP tools:
- `reddit.oauth_authorize` -> returns `authorize_url` + `state`
- complete user consent in browser
- `reddit.oauth_complete(code, state)` -> returns `session_id`
- pass `session_id` into write tools

## Automated write policy
- Write tools require explicit confirmation by passing `confirm_automated_action=true`.
- When disclosure is enabled, the server appends this suffix to write text fields:
  - `Built with AI, shared with care.`
- The suffix is deterministic and not duplicated if it already exists.
- Configure behavior with:
  - `WRITE_REQUIRE_CONFIRMATION`
  - `AUTOMATION_DISCLOSURE_ENABLED`
  - `AUTOMATION_DISCLOSURE_TEXT`

## Quality gates
- Lint: `uv run ruff check .`
- Format check: `uv run ruff format --check .`
- Type check: `uv run mypy src tests`
- Tests: `uv run pytest`
- Pre-commit: `uv run pre-commit run --all-files`

## Security notes
- Never commit `.env` or secrets.
- Use a unique, descriptive Reddit `User-Agent`.
- OAuth tokens are intentionally kept out of logs.

## Docker troubleshooting
- Port already in use:
  - change `MCP_PORT` in `.env`, then re-run `docker compose up --build`.
- OAuth redirect mismatch:
  - ensure Reddit app `redirect uri` exactly matches `REDDIT_REDIRECT_URI`.
- Reddit policy/app registration block:
  - review Responsible Builder Policy and complete any required account steps before retrying app creation.
