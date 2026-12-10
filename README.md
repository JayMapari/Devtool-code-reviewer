# DevTools & Code AI — Python PR Reviewer

A hosted GitHub App MVP that reviews changed Python code, reports advisory inline findings as GitHub Check annotations, and keeps review history in a small dashboard.

## What is included

- FastAPI webhook/API service, PostgreSQL persistence, Celery worker, Redis queue.
- GitHub App authentication and pull request diff/check-run client.
- OpenAI Responses API adapter with Pydantic structured output validation.
- Minimal React dashboard with GitHub OAuth sign-in and installation/review views.
- Unit tests and a versionable review-evaluation fixture format.

Reviews are advisory. The check run concludes successfully even when it contains findings, so it does not act as a merge gate. Repository diffs and source contents are processed in memory and are not persisted. Review summaries and findings are deleted after 30 days.

## Run locally

1. Copy `.env.example` to `.env` and set GitHub App, OAuth, and OpenAI credentials, including `GITHUB_APP_SLUG`. Set the OAuth callback to the dashboard host's `/auth/callback` route. Generate `SESSION_SECRET` with a cryptographically random value.
2. Configure the GitHub App with **Metadata: read**, **Contents: read**, **Pull requests: read and write**, and **Checks: read and write**. Subscribe to `installation`, `installation_repositories`, and `pull_request` events. Set the webhook URL to the dashboard host's `/webhooks/github` route and use the configured webhook secret.
3. Set the GitHub App setup URL to `/` and OAuth callback URL to the configured callback URL. Add the public service URL `/webhooks/github` as the webhook URL.
4. Run `docker compose up --build`. Open `http://localhost:5173` for the dashboard. Install the GitHub App on a test repository and open or update a pull request.

For local webhook development, expose the dashboard port with a tunnel and use its public URL in the GitHub App settings. The dashboard image accepts `VITE_API_BASE` and `VITE_GITHUB_APP_SLUG` build arguments for hosted deployments. Keep the dashboard and API on the same site so the OAuth session cookie works with browser defaults. Do not commit `.env` or private keys.

## Configuration and interfaces

- `POST /webhooks/github`: verifies `X-Hub-Signature-256`, de-duplicates `X-GitHub-Delivery`, stores the queued review record, then enqueues processing.
- `GET /api/installations`, `GET /api/repositories`, `GET /api/reviews`: session-protected dashboard APIs scoped to the signed-in user's GitHub organizations and account; `PATCH /api/repositories/{repository_id}` toggles review processing.
- `GET /auth/github`, `GET /auth/callback`, `POST /auth/logout`: GitHub OAuth session flow. Organization memberships use the `read:org` scope to scope dashboard data to the signed-in user's GitHub organizations.
- `GET /health`: liveness endpoint.
- `ReviewProvider.review(diff, context) -> ReviewResult`: provider interface. `Finding` has severity, confidence, file, changed line, title, rationale, and suggested fix.

Set `OPENAI_MODEL` to a model available to your API account. The adapter is isolated behind `ReviewProvider` to allow other providers later.

## Evaluation fixtures

The synthetic JSONL cases under `evals/cases.jsonl` contain `id`, `description`, `diff`, and `expected_findings` with expected `file`, `line`, and `title` fields. Run `cd backend; python ../evals/evaluate.py` with `OPENAI_API_KEY` configured to compare precision and recall. Keep fixtures synthetic or explicitly approved; do not store customer source code. `evals/README.md` describes the format and regression criteria.

## Quality checks

```sh
cd backend
python -m pip install -e '.[dev]'
pytest
ruff check .
```

The integration path requires a configured GitHub App, PostgreSQL, Redis, and OpenAI API key. See `docker-compose.yml` for the local service topology.
