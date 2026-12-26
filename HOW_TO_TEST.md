# Test everything

You need Docker (running) and Python 3 on your machine. Run commands from the `pr-sentinel` folder.
Do the steps in order and stop at the first one that fails.

## 1. Configure

Copy `.env.example` to `.env`. Fill `GITHUB_WEBHOOK_SECRET` and `POSTGRES_PASSWORD`, each with the output of:

    python -c "import secrets; print(secrets.token_hex(32))"

Leave the GitHub App and LLM values empty for now.

## 2. Start

    docker compose up --build -d
    docker compose ps
    curl http://localhost:8000/health

Expect `db`, `redis`, `api`, `worker` running and `{"status":"ok"}`.
In PowerShell use `curl.exe`.

## 3. Automated tests

    docker compose exec db createdb -U sentinel sentinel_test
    docker compose run --rm -u root -v "${PWD}:/repo" worker sh /repo/scripts/run_tests.sh

Expect 19 passed (ai) and 70 passed (backend), none skipped.

## 4. Scanners (no GitHub needed)

    python demo/make_demo.py
    docker compose run --rm -v "${PWD}/demo/scan:/scan:ro" worker python -m app.scan_local /scan

Expect both scanners `ok`: one `github-pat` from Gitleaks, and `py-unsafe-yaml`,
`py-subprocess-shell`, `py-sql-string-built` from Semgrep.

## 5. Webhook and duplicate handling

bash:

    export GITHUB_WEBHOOK_SECRET=<value from .env>

PowerShell:

    $env:GITHUB_WEBHOOK_SECRET="<value from .env>"

Then:

    python backend/scripts/send_test_webhook.py demo-1
    python backend/scripts/send_test_webhook.py demo-1
    docker compose logs worker

Expect `queued`, then `duplicate`. The run then **fails** in the worker, which is correct: this
repository is made up and no GitHub App is configured.

## 6. Real pull request

Follow "Connect a real GitHub App" in `README.md`, using a test repository. After filling
`GITHUB_APP_ID` and `GITHUB_PRIVATE_KEY_B64`:

    docker compose up -d

Open a PR that adds the contents of `demo/scan/bad.py`. GitHub may block the push because of the
fake token; if so, delete the `TOKEN` line first.
Expect a `PR Sentinel` check and review comments on the PR.

## 7. AI review (optional)

Set `LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY` in `.env`, run `docker compose up -d`, and push a
new commit that has a logic bug, for example a withdrawal that never checks the balance.
The review should name the model. It may or may not find the bug; note what happens.

## If something fails

Send the step number, the command, and its output, plus:

    docker compose logs --tail=50 api worker migrate
    docker compose exec db psql -U sentinel -c "select id, status, error, publish_error, summary->'ai' from analysis_runs"

Remove any keys or tokens from the output before sharing it.

## Start over

    docker compose down -v

## Dashboard (frontend)

1. In the GitHub App settings, add the Client ID/secret to `.env` as `GITHUB_CLIENT_ID` and `GITHUB_CLIENT_SECRET`, and set the Callback URL to `http://localhost:5173/auth/github/callback`.
2. `docker compose up -d --build` (api needs the new env), then in `frontend/`: `npm install && npm run dev`.
3. Open http://localhost:5173, sign in with GitHub, and open a pull request analysis. Or use the Docker route in `frontend/README.md`.
