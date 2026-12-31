# Security assessment

## Scope and attack surface

Testing targets the local EDXSO demo and fictional accounts. The edge serves a static UI and accepts sized, method-checked requests for registration, login, readiness, credits, generation, job status, and the demo examples. There is one application user role and no client-facing administrative route. FastAPI OpenAPI and metrics are reachable only inside the Compose network. Browser assets contain a relative public API path and fictional examples. Account identities, password hashes, job descriptions, and credit rules remain server-side. There is no external provider or object store in this simulation.

An asset inventory follows the boundary diagram in [architecture](architecture.md). PostgreSQL stores account, job and settlement records. The worker receives job IDs through Redis. Redis and PostgreSQL have no host-published ports. Prometheus and Grafana bind to loopback. The database bootstrap identity can create the schema. The runtime identity has only `SELECT`, `INSERT`, and `UPDATE` on the three application tables, alongside database connection and public schema usage. PostgreSQL row-level security is not used. The job query filters by both job and authenticated owner, and the test suite verifies a different account receives `404`.

## Risk map

```mermaid
quadrantChart
    title Local demonstration risk assessment
    x-axis Lower likelihood --> Higher likelihood
    y-axis Lower impact --> Higher impact
    quadrant-1 Prioritize mitigation
    quadrant-2 Monitor and verify
    quadrant-3 Keep routine controls
    quadrant-4 Limit abuse
    Cross-account job disclosure: [0.37, 0.86]
    Duplicate credit charge: [0.68, 0.80]
    Exposed privileged credentials: [0.61, 0.94]
    Edge route discovery: [0.68, 0.43]
    Bulk demo catalog access: [0.83, 0.28]
```

The map uses qualitative pre-control estimates. Coordinates show the relative likelihood and impact for this exercise.

| Asset | Exposure | Control and evidence |
| --- | --- | --- |
| Job metadata | High impact if disclosed across accounts | JWT verification and owner-scoped lookup. Cross-account and unauthenticated checks in `tests/test_studio.py` |
| Credits | High impact if a request is replayed or retried | Account row lock, scoped idempotency key, per-job ledger and guarded settlement. Duplicate and failure tests |
| Credentials | High impact if shipped or logged | `.env` exclusion, separate runtime and administrator credentials, placeholder template and CI secret scan |
| API schema and metrics | Moderate exposure of internal routes or telemetry | Edge allowlist and private API. Host-edge checks in the evidence index |
| Public example catalog | Lower sensitivity but automatable | Same-origin confirmation, short-lived signed cookie and edge rate limits. Controlled burst evidence |
| Generation implementation | Commercial sensitivity | Worker-only execution and no implementation material in the frontend. Public response contains only job metadata |

## Findings register

| ID | Severity | Asset and evidence | Impact | Fix and owner | Retest |
| --- | --- | --- | --- | --- | --- |
| S-01 | Medium | API schema was reachable from a previously running local application on `/openapi.json` | Unnecessary public endpoint and schema discovery | Edge route allowlist, platform owner | Public edge returns `404`. See the security evidence |
| S-02 | Medium | Initial FastAPI service accepted direct traffic without a configured edge limit | Repeated requests may consume API resources | Per-IP rate limits and structured edge logs, platform owner | Bounded local request burst and HTTP status counts in evidence |
| S-03 | High | Initial runtime used the database initialization role in Compose | API compromise could permit schema and administrative operations | Separate bootstrap role and runtime grants, platform owner | Database role review and permissions check in the evidence index |
| S-04 | High | A job ID alone would be unsafe as a record lookup key | Cross-account access to customer metadata | Owner predicate and symmetric `404` handling, API owner | Two-account integration test. Unauthenticated request returns `401` |
| S-05 | Medium | Published demo examples can be requested repeatedly | Bulk extraction from one network identity | Signed confirmation cookie and lower demo rate limit, edge owner | Direct request rejected and bounded burst throttled. A simple scripted client can still complete the confirmation |
| S-06 | Medium | Public edge infrastructure is a local demonstration | Hosted TLS, managed bot controls, alert delivery and private operator access need review | Apply hosted rollout controls before exposure, platform owner | Open for hosted deployment |

## Controls and testing method

The frontend uses the published same-origin `config.json` and sends user tokens in the `Authorization` header. Tokens reside in page memory. Passwords are hashed with Argon2. The public catalog uses a separate audience-scoped, short-lived signed confirmation cookie. This cookie is a basic demonstration of an interaction gate. It does not establish human identity or stop a determined client from repeating the flow. Nginx enforces a route and method allowlist, a 16 KiB body limit, response security headers, and per-IP limits. A hosted setup should use TLS, managed bot detection, and appropriately scoped source-IP rate limits. The local rules provide app-specific request controls and do not perform general-purpose attack signature inspection.

The controlled local request bursts use a fixed 25 requests and synthetic prompts. In the prior image, a burst of unauthorized credit requests returned 25 responses with status `401`, and `/openapi.json` returned `200`. The new edge returned 14 responses with status `401` and 11 with `429` during the credit burst. It returned `404` for `/openapi.json` and `/metrics`. The catalog returned `403` without confirmation and `200` after confirmation. A separate burst to the catalog produced 23 rate-limit responses. Review browser source and requests for proprietary prompts, database credentials, and signing keys. Avoid copying tokens or passwords into artifacts. [Before results](../evidence/security-before.json) · [After results](../evidence/security-after.json)

CI checks Python dependencies, scans committed history for secrets, and scans the built image. Test failures, dependency advisories, credential findings, and fixable high or critical image findings block the workflow. Other image findings appear in the report for triage. Exception reviews require an accountable owner and expiry rather than silently ignoring a finding. Two security alerts flag repeated login rejections and unusual API traffic. The incident response procedure is in the [operations runbook](operations.md).
