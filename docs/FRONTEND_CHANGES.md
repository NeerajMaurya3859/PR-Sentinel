# Frontend phase: change record

## Backend changes (the only ones, each needed for the dashboard)

| File | Change | Why |
|---|---|---|
| `backend/app/github/ingest.py` | Removed a 3-line early return for duplicate deliveries | It broke `test_queue_outage_is_recovered_by_redelivery` (you chose to fix it). Your `is_new_delivery and run.status == "failed"` edit is kept |
| `backend/app/config.py` | Added `github_client_id`, `github_client_secret`, `public_url`, `session_hours` | GitHub sign-in |
| `backend/app/db/models.py` | Added `DashboardSession` | Server-side sessions |
| `backend/migrations/versions/0005_dashboard_sessions.py` | New table `dashboard_sessions` | Same |
| `backend/app/api/auth.py` | New: login, callback, `/auth/me`, logout | Sign-in |
| `backend/app/api/dashboard.py` | New: read API under `/api/v1`, including findings per day | The backend had no read endpoints |
| `backend/app/main.py` | Includes the two routers | Wiring |
| `docker-compose.yml` | `api` gets its own `environment:` (adds client id/secret, PUBLIC_URL). Worker and migrate unchanged | The api needs login settings but not the private key |
| `.env.example` | Added the three new variables | Documentation |
| `backend/tests/test_dashboard.py` | New, 19 tests | Coverage |

Not touched: worker, scanners, risk rules, publishing, AI package, earlier migrations, demo code, `.github/modernize/`.

## New files
- `frontend/` (all of it): config files, `src/api`, `src/lib`, `src/components`, `src/pages`, `src/test`, `Dockerfile`, `nginx.conf`, `README.md`
- `docker-compose.frontend.yml`
- `docs/FRONTEND_CHANGES.md` (this file)

## Documentation updated
`README.md`, `HOW_TO_TEST.md`, `docs/API_DOCUMENTATION.md`, `docs/SECURITY.md`, `docs/ENGINEERING_DECISIONS.md` (15-17), `docs/TESTING.md`

## Results (executed)
- Backend: 89 passed (70 existing + 19 new, including the findings-per-day check). AI package: 19 passed. `alembic check`: no drift.
- Frontend: `tsc` clean, 18 tests passed, `npm run build` succeeded.
- Real API + Celery worker with a fake GitHub produced a run; the dashboard read it through the Vite proxy; pages checked in headless Chrome (light, dark, phone width).

## Not verified
- Sign-in against real GitHub (tested with a mocked GitHub only; the integration run used a session row inserted by hand)
- Docker build of the frontend image, nginx proxying, and the modified Compose file (no Docker here)

## Limitations
- No code snippets are stored; findings link to the line on GitHub
- Scanner findings have no fix text
- Repository access refreshes only at sign-in; no rate limiting
