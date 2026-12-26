# PR Sentinel dashboard

React, TypeScript, Vite, Tailwind, React Router, TanStack Query. It reads the backend's `/api/v1` and signs users in with GitHub.
It holds no keys.

## Run it for development

    cd frontend
    npm install
    npm run dev          # http://localhost:5173, proxies /api and /auth to http://localhost:8000

Set `DEV_API_TARGET` if the API is elsewhere. Leave `VITE_API_BASE_URL` empty: the app is built for one origin.

Other commands: `npm test`, `npm run typecheck`, `npm run build`, `npm run gen:api` (regenerates `src/api/schema.d.ts` from the running API).

## GitHub App setup for sign-in

In the GitHub App's settings:
1. Copy the **Client ID** and create a **Client secret**.
2. Set **Callback URL** to `<PUBLIC_URL>/auth/github/callback` (for local use `http://localhost:5173/auth/github/callback`).
3. Put `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET` and `PUBLIC_URL` in the root `.env`, then recreate the api container.

## Run it in Docker (optional, separate file)

    docker compose -f docker-compose.yml -f docker-compose.frontend.yml up --build

The dashboard is then at http://localhost:5173. nginx serves the build and forwards `/api` and `/auth` to the `api` service.
The existing Compose file is not changed by this.

## Limits

- Code snippets are not stored; findings link to the line on GitHub.
- Scanner findings have a message but no fix text. AI findings show evidence, impact and a suggested fix.
- Trends cover the last 30 days and start at the first stored analysis.
- Repository access is refreshed only at sign-in.
