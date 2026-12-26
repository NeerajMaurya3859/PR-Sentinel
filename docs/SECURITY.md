# Security

## In place
- HMAC-SHA256 check on the raw body, constant-time comparison, before any JSON parsing
- Body size limit
- Only needed payload fields are validated; commit SHAs must be 40 hex characters
- Secrets come from the environment and are held as `SecretStr`; `.env` and `*.pem` are git-ignored
- Celery accepts JSON only (no pickle); only a run id is queued
- Containers run as a non-root user; database and Redis ports are not published
- Audit event for each new analysis request

- Installation tokens are limited to one repository and never stored; scanning gets read-only
  permissions, publishing gets pull request and check write
- File names and symbols are placed in code spans before posting, so they cannot inject links or mentions
- Repository names are validated before being used in API paths
- Only bot-authored markers count, so a person cannot suppress comments by copying one
- AI review is off by default. Gitleaks lines and common secret shapes are redacted before sending,
  and nothing is sent if the secret scan fails
- Repository text sits inside a random boundary; the model has no tools and cannot set the risk level
  directly, run code or call GitHub
- Model output is schema-checked, must quote a changed line that exists, is escaped and has links broken
- Only the worker receives the private key
- PR code is parsed and pattern-matched, never executed or imported
- Repository scanner configs and inline ignore comments are disabled, using our own Semgrep rules
- Scanners run without a shell and without our secrets in their environment
- Detected secrets are redacted; match text is never stored
- File paths are checked for traversal; files are written fresh to a temporary folder and deleted
- Limits: 100 files, 500 KB per file, 5 MB per PR, scanner timeouts

## Known gaps
- Scanners run as the same user as the worker, with no sandbox or network block. A bug in a parser
  would not be contained. A separate, network-less scanner container is the next hardening step.
- Only the final state of changed files is scanned. A secret added in one commit and removed in a
  later one is missed.
- Another bot with comment access could copy a marker and suppress a comment
- Findings are posted on public repositories where anyone can read them, including where a secret is
- Prompt injection is limited, not prevented: text in a PR can still make the model stay silent or
  report something misleading. Scanner findings are unaffected
- Redaction can miss unusual secrets, which would then reach the LLM provider
- No rate limiting on the API
- User access control (Phase 6), data retention and uninstall cleanup

PR titles, file paths and symbol names are stored as untrusted text and must be escaped wherever they are shown.

## Dashboard sign-in (added with the frontend)

- Sign-in uses the GitHub App's user authorization. The user's GitHub token is used once to read their name and the
  repositories their installations can reach, then discarded. It is never stored.
- The session cookie is HttpOnly, SameSite=Lax, and Secure when `PUBLIC_URL` is https. The database holds only its hash.
- The OAuth `state` is a random cookie value checked with a constant-time compare.
- Every `/api/v1` query is filtered to the user's repository ids. Other users' runs return 404.
- The browser bundle contains no keys. The Vite env var `VITE_API_BASE_URL` is empty by default and must never hold a secret.
- Limits: access is read at sign-in, so a user removed from a repository keeps seeing it until the session expires
  (8 hours by default) or they sign out. There is still no rate limiting. The login flow has been tested only with a mocked GitHub.
