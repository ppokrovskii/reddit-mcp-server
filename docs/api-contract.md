# API Contract (v1)

## Common Response Envelope

```json
{
  "ok": true,
  "data": {},
  "meta": {}
}
```

```json
{
  "ok": false,
  "error": { "code": "RATE_LIMITED", "message": "Retry later", "retryable": true }
}
```

## Tools

### `reddit.oauth_authorize`
- Input: none
- Output: `authorize_url`, `state`

### `reddit.oauth_complete`
- Input: `code`, `state`
- Output: `session_id`, `scope`

### `reddit.oauth_refresh`
- Input: `session_id`
- Output: `session_id`, `scope`

### `reddit.search_posts`
- Input: `query`, optional `subreddit`, `sort`, `time`, `type`, `limit`, `after`, `session_id`
- Output: normalized Reddit listing payload + rate-limit metadata

### `reddit.get_comments`
- Input: `post_id` (`t3_*`), `subreddit`, optional `comment_id` (`t1_*`), `sort`, `depth`, `limit`, `context`, `session_id`
- Output: Reddit comment thread payload + rate-limit metadata

### `reddit.create_post`
- Input: `session_id`, `subreddit`, `title`, `kind` (`self|link`), `body`, `url`, optional flags
- Output: Reddit submit result payload

### `reddit.create_comment`
- Input: `session_id`, `parent_id` (`t3_*|t1_*`), `body`
- Output: Reddit comment result payload
