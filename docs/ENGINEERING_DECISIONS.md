# Engineering decisions

## 1. Modular monolith plus worker
- Problem: GitHub expects a reply within 10 seconds; analysis takes longer.
- Alternatives: analyze in the request; FastAPI background tasks; microservices.
- Chosen: one codebase, API and Celery worker processes. `ai/` is an imported package.
- Why: jobs survive API restarts, without network calls between services.
- Trade-off: Redis is one more thing to run. API and worker deploy together.

## 2. Idempotency enforced by the database
- Problem: redeliveries and simultaneous events can duplicate work.
- Alternatives: check-then-insert in Python; Redis locks.
- Chosen: unique constraints, a row lock while publishing, an atomic claim in the worker.
- Why: the guarantee holds across processes.
- Trade-off: the row lock is held during the Redis publish (bounded by timeouts).
- Limitation: a crash between publish and commit can publish twice; the claim absorbs it.
  Testing found the first version published one run 8 times under concurrent events; the lock fixed it.

## 3. Publish after commit, recover by hand
- Problem: PostgreSQL and Redis cannot commit together.
- Alternatives: transactional outbox with a relay process.
- Chosen: `enqueued_at` column, redelivery, and `python -m app.worker.requeue`.
- Why: far less code for the current scale.
- Limitation: recovery is not automatic. GitHub does not redeliver failed webhooks by itself.

## 4. Synchronous SQLAlchemy
- Alternatives: async SQLAlchemy.
- Chosen: sync sessions, run in a thread pool from the async route.
- Why: the worker is synchronous too, so both share one style.
- Trade-off: lower peak concurrency in the API.

## 5. Scan changed files only, from a temporary folder
- Problem: scanners need files; cloning brings in repository config and much more data.
- Alternatives: clone the repository; download an archive.
- Chosen: compare the two stored commits, fetch changed blobs, write them to a temporary folder.
- Why: bounded work, nothing from the PR configures the tools, results match the run's commits.
- Trade-off: rules needing cross-file context see less. GitHub caps a comparison at 300 files.

## 6. Keep findings outside changed lines, but mark them
- Alternatives: discard them.
- Chosen: `in_diff` flag, so publishing can comment only where the PR wrote code.
- Trade-off: some stored findings are old problems in touched files.

## 7. Release the run before retrying
- Problem: a task that claimed a run and then asked for a retry left it `running`, so the retry
  skipped it. Phase 1 had this flaw in its database-error retry.
- Chosen: set the run back to `queued` before retrying.
- Limitation: if the database is still down, the release fails too; `requeue` recovers the run.

## 8. Publishing is a separate, repeatable task
- Problem: GitHub can fail after scanning succeeded, or time out after accepting a post.
- Alternatives: post inside the analysis task.
- Chosen: second Celery task, row lock, markers checked before posting, check run matched by run id.
- Trade-off: the lock and a transaction stay open during GitHub calls.
- Limitation: repeated comments are matched by file, line and rule; a moved outdated one can reappear.

## 9. Fixed risk rules, advisory check
- Alternatives: a weighted score; letting a model decide; failing the build.
- Chosen: a short rule table and `success` or `neutral`.
- Why: anyone can explain a result, and false positives do not block work.
- Trade-off: coarse. The thresholds are a starting point, not measured.

## 10. Documented `/repos/{owner}/{repo}` URLs
- Phase 2 used `/repositories/{id}` paths, which are not the documented form. Replaced.
- Limitation: a renamed repository is picked up on its next webhook.

## 11. OpenAI-compatible HTTP, no vendor SDK
- Alternatives: one vendor SDK; a framework such as LangChain.
- Chosen: a small client for `chat/completions`.
- Why: hosted and local models work by changing settings, and every step is visible.
- Trade-off: provider-specific features are unused. Real providers are not yet tested.

## 12. Verify model claims against the prompt
- Problem: models invent files, lines and code.
- Chosen: the finding must name a changed line we sent and quote code from it.
- Trade-off: real issues are dropped when quoted loosely or about unchanged code.
- Limitation: a correct quote does not make the reasoning correct.

## 13. AI is optional and fails softly
- Chosen: off by default; a failure keeps scanner results and marks the run `partial`.
- Why: a paid external service must not be required for basic checks.

## 14. Weaker weight for unsure suggestions
- AI severity cannot be critical; medium confidence caps it at medium, low confidence at low.
- These caps are a judgement call to be tested against the benchmark.

## 15. Dashboard sign-in with GitHub
- Chosen: GitHub App user authorization, server-side session, results limited to the user's repositories.
- Why: a shared token would show every repository to everyone. The user token is discarded after one read.
- Cost: access changes show up only at the next sign-in.

## 16. Findings: evidence and links, not stored code
- Chosen: show scanner message, rule, file, line, AI evidence, and a GitHub permalink. No code snippets are stored.
- Why: storing source would widen what a database leak exposes. The link opens the exact line on GitHub.

## 17. "Critical" in the dashboard
- Stored findings are high, medium or low. The dashboard calls a Gitleaks secret critical and subtracts it from High.
- Trends: the overview has two charts. "Findings over time" counts findings per day by severity, using each pull request's last finished analysis of that day (so reruns are not double counted). "Analysis activity" counts analyses per day.
- Both come from stored runs, so history starts from the first stored analysis. Nothing is invented for days before that.
