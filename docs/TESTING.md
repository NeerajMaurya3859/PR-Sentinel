# Testing

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt -e ../ai
# needs PostgreSQL with an empty database; its tables are truncated by the tests
export TEST_DATABASE_URL=postgresql+psycopg://sentinel:<password>@localhost:5432/sentinel_test
pytest
```

Last run (Python 3.13, PostgreSQL 16, Semgrep 1.189.0, Gitleaks 8.30.0): 70 passed in `backend/`, 19 in `ai/`.
Scanner tests are skipped if the two tools are not on PATH, so check the skip count.

Covered: everything from Phase 1, plus diff parsing, deleted, renamed, binary, oversized and unsafe
files, token scoping, rate limits, secret redaction, attempts to silence scanners, retry release,
and webhook to stored finding with GitHub mocked.

A manual run with a real Celery worker, a fake GitHub and a fake model server posted 8 scanner comments
and 1 AI comment, rejected 1 invented finding, dropped 1 duplicate of a scanner finding, and sent no
planted token to the model or to GitHub.

Not verified: any real LLM provider or the quality of its findings, Docker image build and Compose
startup, the real GitHub API, behaviour during a live database outage.

## Phase 6: dashboard

- `backend/tests/test_dashboard.py` (19 tests): sign-in with a mocked GitHub, state and session checks, repository scoping,
  counts, pagination, settings never containing secrets.
- `frontend`: `npm test` (16 tests: formatting, API errors, page states) and `npm run build` (type check plus bundle).
- Manual: the real API and worker, with a fake GitHub, produced a run; the Vite proxy served it to the dashboard, checked
  in headless Chrome (light, dark, phone width).

Not verified: sign-in against real GitHub, Docker build of the frontend image, nginx proxying.
