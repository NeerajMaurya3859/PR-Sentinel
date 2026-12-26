# API

Interactive OpenAPI docs: `http://localhost:8000/docs`

## GET /health
`200 {"status":"ok"}`. Process liveness only; it does not check the database or Redis.

## POST /webhooks/github
Headers: `X-Hub-Signature-256`, `X-GitHub-Event`, `X-GitHub-Delivery`.

| Status | Meaning |
|---|---|
| 200 | `pong` |
| 202 | `queued`, `duplicate` or `ignored` |
| 400 | Invalid payload or delivery id |
| 401 | Bad signature |
| 413 | Body over 5 MB |
| 503 | Could not store or queue |

Errors: `{"error": {"code": "...", "message": "..."}}`

Authentication for this route is the signature.

## Sign-in (dashboard)

| Route | Purpose |
|---|---|
| `GET /auth/github/login` | Sets a state cookie and redirects to GitHub |
| `GET /auth/github/callback` | Checks state, exchanges the code, stores a session, redirects to `PUBLIC_URL`. Failures redirect to `/login?error=denied|state|github|not_configured` |
| `GET /auth/me` | `{login, avatar_url, repository_count}` or 401 |
| `POST /auth/logout` | 204, deletes the session |

The session is an HttpOnly cookie (`sentinel_session`). Only its SHA-256 hash is stored.

## Read API (`/api/v1`, session required)

Every query is limited to repositories where the signed-in user can see the GitHub App installation. A run that belongs to
another repository answers 404, the same as a run that does not exist.

| Route | Returns |
|---|---|
| `GET /overview` | Counts, findings by severity and source, PR risk levels, runs per day and findings per day by severity (30 days) |
| `GET /repositories` | Repositories with PR and run counts |
| `GET /pull-requests` | `repository_id`, `limit`, `offset` |
| `GET /runs` | `pull_request_id`, `repository_id`, `status`, `limit`, `offset` |
| `GET /runs/{id}` | Run detail: scanner status, AI record, skipped files, all findings with a GitHub link to the line |
| `GET /settings` | Feature flags, model name, scanner availability and limits. Never secrets |

Counted findings are those on lines the pull request changed (`counted: true`). Findings on old lines are returned but flagged.
The full schema is at `/openapi.json`; the frontend types are generated from it.
