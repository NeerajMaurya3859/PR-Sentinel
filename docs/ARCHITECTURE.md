# Architecture

A modular monolith: one backend codebase run as two processes (API and worker).
The API answers GitHub quickly; slow work happens in the worker.
Solid parts exist today. Items marked "planned" do not.

## High level
```mermaid
flowchart LR
  GH[GitHub] -->|webhook| API[FastAPI]
  API --> DB[(PostgreSQL)]
  API --> R[(Redis)]
  R --> W[Celery worker]
  W --> DB
  W -->|read files| GH
  W --> S[Semgrep and Gitleaks]
  W -->|redacted code, optional| L[LLM API]
  UI[React dashboard - planned] -.-> API
```

## Components
```mermaid
flowchart TB
  subgraph backend
    api[api: routes, errors]
    github[github: signature, payload, ingest]
    db[db: models, sessions]
    worker[worker: claim, retry, requeue]
    analysis[analysis: pipeline]
    diff[diff: patch, limits, symbols]
    scanners[scanners: workspace, semgrep, gitleaks]
    risk[risk: fixed rules]
    publish[publish: report, check run, review]
  end
  ai[ai package: prompt, llm_brain, review; context planned]
  api --> github --> db
  github --> worker --> db
  worker --> analysis --> diff --> github
  analysis --> scanners
  analysis --> db
  analysis --> risk
  worker --> publish --> github
  publish --> db
  analysis --> ai
```

## Data flow
```mermaid
flowchart LR
  A[raw body] --> B{signature ok?}
  B -->|no| X[401, nothing stored]
  B -->|yes| C[validate fields] --> D[(delivery, PR, run)] --> E[queue run id] --> F[worker claims run]
```
Only the run id goes through Redis. PostgreSQL holds the state.

## Sequence
```mermaid
sequenceDiagram
  GitHub->>API: pull_request webhook
  API->>API: verify signature, validate
  API->>DB: insert or find run, commit
  API->>DB: lock run row
  API->>Redis: publish run id
  API->>DB: set enqueued_at
  API-->>GitHub: 202
  Redis->>Worker: run id
  Worker->>DB: atomic claim (queued to running)
  Worker->>GitHub: installation token, compare, blobs
  Worker->>Worker: Semgrep and Gitleaks in a temp folder
  Worker->>LLM: redacted changed code
  Worker->>Worker: validate and check evidence
  Worker->>DB: findings, risk level, publish pending
  Worker->>Redis: publish task
  Redis->>Worker: run id
  Worker->>DB: lock run row
  Worker->>GitHub: check run, review
  Worker->>DB: published
```
