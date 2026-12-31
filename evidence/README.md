# Verification evidence

These artifacts are from the local Compose demo with fictional data. The architecture and security visuals are editable Mermaid diagrams in [the architecture report](../docs/architecture.md). The [load test report](../docs/load-test.md) explains the baseline and limits of the comparison.

| Evidence | Purpose |
| --- | --- |
| [Generation smoke test](generation-smoke.json) | Live worker flow, ownership, idempotency and credit settlement |
| [Structured job trace](job-trace.json) | Request and job correlation across the API, dispatcher, and worker |
| [Security before](security-before.json) and [after](security-after.json) | Local edge exposure and bounded request rates before and after controls |
| [Load baseline](load-baseline.json), [queued comparison](load-queued.json), and [queue observations](load-queue-observations.json) | k6 summaries and queue behavior |
| [Dashboard](dashboard.png), [alert screenshot](generation-alert.png), and [alert timing](alert-drill.json) | Dashboard and alert drill evidence |
| [Studio screenshot](studio.png) | Local frontend |
| [Database grants](database-permissions.json) | Runtime PostgreSQL role privileges |
| [Scan results](scan-results.md) | Verification status for dependency, secret and image scan |

Refer to the factual results in each artifact. The local setup does not use a hosted Cloudflare zone, object storage, real customer data, or an external alert notification service.
