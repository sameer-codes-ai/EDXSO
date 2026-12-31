# Operations and incident response

## Deploy and verify

1. Run the CI checks and record the release commit. Keep database administrator, runtime database, and JWT credentials separate. Set `GENERATION_SECONDS` to a value in the 30–90 second demo range. `GENERATION_COST` defaults to 10.
2. Validate the configuration using `docker compose config --quiet`. From a fresh checkout, build the API image before bringing up the stack. The worker and bootstrap reuse that image.
3. Use `docker compose up -d --wait`. Check `docker compose ps -a`. The bootstrap container exits successfully after applying the schema and permissions. The API starts after bootstrap and checks that it can read the user table.
4. Verify `/health` and `/api/ready` through the edge. Register a fictional account, submit one job, and compare available credits before submission, immediately after reservation, and after success. Watch the generation probe and worker indicators.
5. For hosting beyond the local demo, put a managed TLS edge in front of the application, configure trusted source-IP forwarding, disable the demo challenge or replace it with a managed bot challenge, and restrict monitoring access to operators. Configure a notification receiver and validate delivery before using the alerts operationally.

The default host bindings are `127.0.0.1:8000` for the web studio, `127.0.0.1:3000` for Grafana, and `127.0.0.1:9090` for Prometheus. `STUDIO_PORT`, `GRAFANA_PORT`, and `PROMETHEUS_PORT` in `.env` can relocate them. A directly supplied `DATABASE_URL` for local Python runs may be a SQLite URL, a plain PostgreSQL URL, or an explicit installed driver URL. Percent-encode separators in string URLs. Compose passes the raw password separately.

## Roll back

Record release commits and image tags before deploy. Roll back the application, edge assets, worker, and dispatcher as a set to a compatible image and release checkout. Set `APP_TAG` to the chosen image tag. Preserve PostgreSQL and Redis volumes. Keep schema changes backward-compatible or restore a tested backup under a separate incident plan. Run the readiness and job smoke checks after rolling back. Avoid resubmitting jobs that already reached a terminal state.

On an existing volume, the PostgreSQL image applies administrator environment values during initialization. If the administrator password changes, use an authorized local `psql` connection and its `\password` prompt to synchronize the persisted role, then test the connection over the Docker network. The bootstrap service applies the runtime role password from current configuration. Preserve the volume during both operations.

## Alert responses

| Alert | First response | Owner |
| --- | --- | --- |
| Generation route unavailable | Inspect the published `config.json`, check `/api/ready`, and correlate the alert with the last deployment | On-call developer |
| API server errors | Search API logs by request ID, inspect dependency metrics, and compare against release time | API owner |
| Queue age high | Check PostgreSQL pending jobs, Redis depth, and available worker slots | Worker owner |
| Worker unavailable | Review worker and dispatcher logs, verify Redis, restore workers, and confirm pending jobs resume | Worker owner |
| Repeated login rejections | Compare the edge access pattern with known synthetic testing, then review source rates and successful logins | Security owner |
| Abnormal API volume | Confirm whether a load test is scheduled and review rate-limit rejections and source concentration | Security owner |

## Incident response

1. **Triage.** Record incident start, alert name, version, synthetic result, and impact estimate. Assign an incident lead and owners for the API, queue, and credits.
2. **Contain.** Pause deployments. Roll back a broken frontend or temporarily stop new generation requests while keeping job reads available. Preserve the database volume and let in-flight workers drain where safe.
3. **Preserve evidence.** Export time-bounded edge, API, worker, and dispatcher logs with request/job IDs. Preserve release metadata, Prometheus samples, and read-only snapshots of affected job and ledger rows. Restrict access and redact account details.
4. **Remediate.** Fix routing or restore worker capacity. Use the credit ledger to reconcile pending, abandoned, successful, and failed jobs. Dry-run refunds and require a second reviewer before applying adjustments.
5. **Recover.** Verify health, an authenticated generation, successful settlement, and release on failure. Confirm that alerts resolve, backlog age decreases, and the error rate returns to baseline.
6. **Communicate.** State known impact, workaround, refund status, and the next update time for affected users. Publish a blameless postmortem with accountable follow-up owners.

Alerts are evaluated in Prometheus. The local demonstration uses its alert UI, with no external notification destination configured. API and worker events use JSON with request and job identifiers. Application logs omit credentials and descriptions.

To reproduce the frontend incident locally, run `python tests/capture_monitoring.py` while the local stack is running. Set `STUDIO_PROMETHEUS_URL` and `STUDIO_GRAFANA_URL` if the monitoring ports differ from 9190 and 3100, and set `STUDIO_CHROME` if Chrome is installed elsewhere. The script redirects only the probe to an isolated fixture, captures the firing alert, restores the normal probe, and verifies recovery. The normal studio edge continues serving its own configuration. [Observed drill](../evidence/alert-drill.json)
