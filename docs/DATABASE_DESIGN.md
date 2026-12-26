# Database

```mermaid
erDiagram
  installations ||--o{ repositories : has
  repositories ||--o{ pull_requests : has
  pull_requests ||--o{ analysis_runs : has
  analysis_runs ||--o{ scanner_results : has
  analysis_runs ||--o{ findings : has
  webhook_deliveries { string delivery_id PK }
  audit_events { int id PK }
  analysis_runs {
    string head_sha
    string base_sha
    string analysis_version
    string status
  }
```

- GitHub ids are used as keys for installations and repositories.
- Unique `(pull_request_id, head_sha, analysis_version)` makes runs idempotent and traceable.
- Status: `queued` > `running` > `completed`, `partial` or `failed`. Runs left as `acknowledged` by Phase 1 are not reprocessed.
- Publishing state is separate from analysis state: `publish_status` is `pending`, `published` or `failed`.
  `risk_level`, `check_run_id` and `review_id` are stored on the run.
- AI findings (`source = 'ai'`) also store confidence, evidence, impact and suggestion.
  Evidence is one line of source code. `summary.ai` holds status, tokens, latency and cost.
- `findings.source` says which tool reported it; `in_diff` says whether the PR wrote that line (null: unknown).
- `analysis_runs.summary` holds scanned files, skipped files with reasons, and changed symbols.
- Planned: users, code_symbols, finding_feedback.
- No tokens or keys are stored. File paths, symbol names and one-line AI evidence quotes are.
- Planned retention: delete old deliveries, and delete repository data on uninstall.
