# PR Sentinel

An AI-powered GitHub Pull Request security review platform that automatically analyzes code changes, detects security issues, evaluates pull-request risk, and publishes review findings back to GitHub.

PR Sentinel connects to GitHub through a GitHub App and processes pull-request events through an asynchronous analysis pipeline. It combines static analysis and secret detection with an optional LLM-powered review, then makes the results available through a web dashboard and GitHub comments.

## Table of Contents

- [Problem Statement](#problem-statement)
- [Objectives](#objectives)
- [Features](#features)
- [Dashboard Preview](#dashboard-preview)
- [Architecture](#architecture)
- [Tech Stack](#tech-stack)
- [Requirements](#requirements)
- [Getting Started](#getting-started)
  - [Configure Environment Variables](#configure-environment-variables)
  - [Run the Application with Docker Compose](#run-the-application-with-docker-compose)
  - [Access the Dashboard](#access-the-dashboard)
- [How It Works](#how-it-works)
- [Testing](#testing)
- [Security Considerations](#security-considerations)
- [Notes and Limitations](#notes-and-limitations)
- [Future Scope](#future-scope)
- [Project Structure](#project-structure)
- [Author](#author)

## Problem Statement

Code reviews are an important part of software development, but reviewing every pull request for security issues can be time-consuming. Security problems such as unsafe command execution, insecure code patterns, and accidentally committed secrets may be overlooked during manual reviews.

Developers also need a clear way to understand the risk associated with a pull request and to see actionable findings in the context of their GitHub workflow.

PR Sentinel aims to automate part of this review process by analyzing changed code when a pull request is opened or updated. It combines established security scanners with optional AI-assisted review and publishes the resulting findings so developers can investigate them before merging.

## Objectives

1. Integrate with GitHub using a GitHub App.
2. Receive pull-request events through secure webhook handling.
3. Collect pull-request metadata, changed files, and code diffs.
4. Run static analysis against changed code.
5. Detect potential secrets in code changes.
6. Optionally use an LLM to identify additional suspicious code patterns.
7. Normalize findings and calculate a pull-request risk level.
8. Store analysis runs and findings in PostgreSQL.
9. Process analysis jobs asynchronously using Celery and Redis.
10. Publish review results back to GitHub.
11. Provide a dashboard to inspect repositories, pull requests, analysis runs, and findings.

## Features

### 1. GitHub App Integration

- Connect repositories through a GitHub App installation.
- Receive pull-request webhook events.
- Validate webhook signatures before processing events.
- Retrieve pull-request information and changed-file diffs through the GitHub API.
- Support GitHub sign-in for the dashboard.

### 2. Automated Pull Request Analysis

- Trigger analysis from supported pull-request events.
- Collect changed files and patch data.
- Run the analysis pipeline asynchronously.
- Track analysis states such as pending, running, completed, partial, and failed.
- Retain analysis history for dashboard inspection.

### 3. Static Analysis with Semgrep

- Run Semgrep against the collected code changes.
- Detect security-relevant code patterns using configured rules.
- Normalize scanner output into the platform's finding format.
- Include finding details such as severity, file, and code location when available.

### 4. Secret Detection with Gitleaks

- Scan code changes for potential exposed secrets.
- Treat detected secrets as high-priority security findings.
- Avoid displaying secret values in review output.
- Include secret-detection results in the analysis and risk summary.

### 5. AI-Assisted Code Review

- Integrate an OpenAI-compatible LLM endpoint.
- Support configurable model and provider settings through environment variables.
- Use AI review as an optional analysis stage.
- Treat AI-generated results as suspicious-code signals that require developer verification, not as confirmed vulnerabilities.
- Keep AI review disabled when the required provider configuration is not supplied.

### 6. Risk Scoring

- Aggregate findings from the analysis pipeline.
- Calculate an overall pull-request risk level.
- Present severity counts and risk information in the dashboard.
- Distinguish confirmed scanner findings from AI-generated suspicions.

### 7. GitHub Review Publishing

- Publish analysis results back to the corresponding GitHub pull request.
- Include actionable finding information in the review output.
- Keep the dashboard analysis record associated with the relevant pull request and commit.

### 8. Web Dashboard

- GitHub-based dashboard sign-in.
- Overview of connected repositories and analyzed pull requests.
- Analysis history with status and risk filters.
- Pull-request and repository views.
- Detailed analysis and finding views.
- Settings page showing GitHub integration, scanner availability, AI review status, and analysis limits.
- Automatic refresh for pending and running analyses.

## Dashboard Preview

### Overview

The overview page summarizes connected repositories, analyzed pull requests, analysis activity, and finding severity.
![image alt](https://github.com/NeerajMaurya3859/PR-Sentinel/blob/76a0084329925eb11067440af263bc182bbb9b33/Screenshot%202026-12-23%20191045.png)

### Analysis History

The analysis page lists pull-request analysis runs, their status, risk level, finding counts, commit, and execution duration.
![image alt](https://github.com/NeerajMaurya3859/PR-Sentinel/blob/1f1b5967c89dd15f50de79858a4da4646233aed4/Screenshot%202026-12-23%20191125.png)

### Settings

The settings page displays GitHub integration status, AI review configuration, installed scanners, and configured analysis limits.

![image alt](https://github.com/NeerajMaurya3859/PR-Sentinel/blob/8486010df1d7d84aa9e53d2a888a51e9841a2a12/Screenshot%202026-12-23%20191126.png)

## Architecture

```text
                 GitHub
                    |
          Pull Request Webhook
                    |
                    v
          FastAPI Webhook Endpoint
                    |
          Verify Signature / Event
                    |
                    v
             Redis Queue
                    |
                    v
             Celery Worker
                    |
                    v
          Pull Request Ingestion
          (metadata, files, diffs)
                    |
                    v
             Analysis Pipeline
              /      |       \
             /       |        \
            v        v         v
         Semgrep  Gitleaks   Optional LLM
            \        |         /
             \       |        /
              v      v       v
             Normalize Findings
                    |
                    v
              Risk Scoring
                    |
              +-----+------+
              |            |
              v            v
          PostgreSQL   GitHub Publisher
              |            |
              v            v
          FastAPI       PR Comments
              |
              v
        React Dashboard
```

The FastAPI service handles API requests and GitHub webhooks. Redis and Celery provide asynchronous job processing. The worker collects pull-request changes and runs the configured analysis stages. Results are persisted in PostgreSQL, exposed through the API, and published back to GitHub.

## Tech Stack

**Frontend**
- React
- TypeScript
- Vite
- Nginx (container serving and API proxy)

**Backend**
- Python
- FastAPI
- Uvicorn
- Celery

**AI Review**
- OpenAI-compatible LLM API
- Gemini-compatible endpoint configuration
- Configurable model, base URL, and API key

**Security Analysis**
- Semgrep
- Gitleaks

**Database and Job Processing**
- PostgreSQL
- pgvector
- Redis
- Celery

**Integration and Deployment**
- GitHub App
- GitHub Webhooks
- Docker
- Docker Compose

## Requirements

- Docker Desktop with Docker Compose.
- A GitHub account.
- A GitHub App configured with the required repository permissions and webhook events.
- A public HTTPS webhook endpoint for a deployed environment.
- An LLM provider API key if AI review is enabled.

## Getting Started

### Configure Environment Variables

Clone the repository and move into the project directory:

```bash
git clone https://github.com/<your-username>/pr-sentinel.git
cd pr-sentinel
```

Create your local environment file from the example:

**Windows PowerShell**

```powershell
Copy-Item .env.example .env
```

Open `.env` and fill in the values required for your GitHub App, database, and application configuration. Use the variable names and comments in `.env.example` as the source of truth for the current configuration.

For local development, configure the GitHub App callback URL to match the dashboard address and callback route used by your local setup. The example configuration uses:

```text
http://localhost:5173/auth/github/callback
```

Do not commit `.env`, private keys, OAuth client secrets, webhook secrets, or LLM API keys.

AI review is optional. Configure the LLM provider variables in `.env` to enable it; leave them empty to keep AI review disabled.

### Run the Application with Docker Compose

Start the backend services and frontend:

```bash
docker compose -f docker-compose.yml -f docker-compose.frontend.yml up -d --build
```

Check the running containers:

```bash
docker compose -f docker-compose.yml -f docker-compose.frontend.yml ps
```

View service logs when troubleshooting:

```bash
docker compose -f docker-compose.yml -f docker-compose.frontend.yml logs -f
```

Stop the application:

```bash
docker compose -f docker-compose.yml -f docker-compose.frontend.yml down
```

The command above does not remove persistent Docker volumes. Avoid adding `-v` unless you intentionally want to delete the persisted database data.

### Access the Dashboard

Open the local dashboard:

```text
http://localhost:5173
```

Sign in with GitHub and authorize the app to access the repositories you want to analyze.

For local webhook development, configure a webhook forwarding method and point the GitHub App webhook URL to the forwarded `/webhooks/github` endpoint. For a public deployment, use a stable HTTPS endpoint and update the GitHub App webhook URL and OAuth callback URL accordingly.

## How It Works

1. A developer opens or updates a pull request in a repository where the GitHub App is installed.
2. GitHub sends the corresponding webhook event to PR Sentinel.
3. The API validates the webhook signature and accepts the supported event.
4. The analysis job is queued for asynchronous processing.
5. A Celery worker retrieves pull-request metadata, changed files, and diffs.
6. Semgrep scans the collected code for configured security patterns.
7. Gitleaks checks the changes for potential exposed secrets.
8. If configured, the AI review stage examines eligible changed code and returns         additional suspicious findings.
9. Findings are normalized and the pull-request risk is calculated.
10. The analysis results are stored in PostgreSQL.
11. PR Sentinel publishes the review output to GitHub and makes the results available in the dashboard.

## Testing

The repository includes tests for backend components and the AI review module.

Run the test commands from the relevant service directories using the dependencies specified by the project:

```bash
# Backend tests
cd backend
pytest

# AI module tests
cd ../ai
pytest
```

For the complete local integration workflow, GitHub App setup, and webhook testing instructions, see [HOW_TO_TEST.md](HOW_TO_TEST.md).

## Security Considerations

- Webhook signatures are validated before webhook events are processed.
- Keep GitHub App private keys, OAuth secrets, webhook secrets, database credentials, and LLM API keys outside version control.
- Use `.env.example` as a template; never publish a populated `.env`.
- Grant the GitHub App only the permissions required by the application.
- AI-generated findings are suggestions and must be verified by a developer.
- Changed code sent to an external LLM provider may leave your infrastructure; enable AI review only when this data flow is acceptable for the repository.
- Do not treat automated scanner output as a substitute for human security review.

## Notes and Limitations

- PR Sentinel analyzes pull-request changes; it is not a complete replacement for a full-repository security audit.
- Larger pull requests may be analyzed partially according to the configured file-count and size limits.
- Static analysis results depend on the configured Semgrep rules and supported languages.
- Secret detection depends on Gitleaks and its detection rules.
- AI review is optional and depends on the configured provider, model, network availability, and API limits.
- AI-generated findings are suspicions, not confirmed vulnerabilities.
- GitHub publishing depends on the GitHub App installation, permissions, and repository access.
- Local webhook testing requires a forwarding service; production webhooks require a reachable HTTPS endpoint.
- The dashboard settings shown in the screenshots reflect the local test configuration and may differ in another environment.

## Future Scope

- Add broader language-specific security rules and scanner integrations.
- Improve analysis of large pull requests and partial results.
- Add configurable policy gates for pull-request risk levels.
- Improve deduplication and prioritization of findings across commits.
- Add richer code-context and remediation guidance.
- Add more robust retry, timeout, and failure-recovery mechanisms.
- Add deployment monitoring and operational metrics.
- Expand integration and end-to-end test coverage.
- Improve multi-user and organization-level administration.

## Project Structure

```text
pr-sentinel/
├── ai/
│   ├── sentinel_ai/
│   └── tests/
├── backend/
│   ├── app/
│   │   ├── analysis/
│   │   ├── api/
│   │   ├── db/
│   │   ├── diff/
│   │   ├── github/
│   │   ├── publish/
│   │   ├── risk/
│   │   ├── scanners/
│   │   └── worker/
│   ├── migrations/
│   ├── scripts/
│   └── tests/
├── docs/
│   └── images/
├── frontend/
│   └── src/
├── scripts/
├── .dockerignore
├── .env.example
├── .gitignore
├── docker-compose.frontend.yml
├── docker-compose.yml
├── HOW_TO_TEST.md
└── README.md
```

## Author

**Neeraj Maurya**
