# EDXSO Ad Studio

A local video-ad generation demo. A request reserves credits and returns a job ID immediately. A separate Celery worker simulates generation for 30 seconds by default. Successful jobs settle their reservations as charges. Failed jobs release their reservations.

## Run the stack

1. Install Docker Desktop or Docker Engine with the Compose plugin. Use a shell at the repository root.
2. Copy `.env.example` to `.env`. Set distinct random values for `POSTGRES_PASSWORD`, `POSTGRES_APP_PASSWORD`, and `JWT_SECRET`. Keep the JWT key at least 32 random bytes and treat `.env` as local secret material. You can generate each value with `python -c "import secrets; print(secrets.token_urlsafe(32))"`.
3. Build and start the services.

   ```sh
   docker compose build api
   docker compose up -d --wait
   ```

4. Open [Ad Studio](http://127.0.0.1:8000/), create a test account, and generate an ad. [Grafana](http://127.0.0.1:3000/d/studio-operations/ad-studio-operations) and [Prometheus alerts](http://127.0.0.1:9090/alerts) bind to loopback.

The bootstrap container creates the schema and provisions a restricted runtime database role. Use the [operations runbook](docs/operations.md) for an existing PostgreSQL volume, deployment checks, rollback, and incident response.

## API

| Method and route | Use |
| --- | --- |
| `GET /health` | API process health |
| `GET /api/ready` | Database and broker readiness |
| `POST /api/register` | JSON email and password. New accounts receive 100 test credits |
| `POST /api/login` | Form fields `username` (email) and `password`. Returns a Bearer access token |
| `GET /api/credits` | Authenticated balance, reserved credits, and available credits |
| `POST /api/generate` | Authenticated JSON description and `Idempotency-Key` header. Returns `202` and a job ID |
| `GET /api/jobs/{id}` | Authenticated status for a job owned by the caller |

Reuse the same idempotency key and description when retrying the same submission. Use a new key for a different job. Job states are `pending`, `queued`, `running`, `succeeded`, and `failed`. Authentication and dashboard access are intentionally scoped to this local demo. The worker generates a simulated outcome and uses fictional data.

## Assignment deliverables

- [Phase plan and checkpoints](docs/implementation-plan.md)
- [System architecture and trust boundaries](docs/architecture.md)
- [Operations, deployment and incident response runbook](docs/operations.md)
- Fictional incident postmortem ([PDF](docs/postmortem.pdf), [source](docs/postmortem.md))
- [Security assessment, findings register and retest method](docs/security.md)
- [Load test method and results](docs/load-test.md)
- [Verification and visual evidence](evidence/README.md)
- [AI assistance disclosure and submission checklist](docs/submission.md)

## Tests

Run `docker compose run --rm --no-deps api python -m pytest -q` after building. The tests use an isolated in-memory database. The [CI workflow](.github/workflows/ci.yml) validates Compose and Prometheus, audits dependencies and Git history, and scans the container image. The [load test](docs/load-test.md) uses the optional `load` profile and 50 fictional accounts.
