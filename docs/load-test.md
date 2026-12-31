# Load test report

## Method

The k6 `load` profile runs 50 virtual users in one burst, with one submission per virtual user. The synchronous baseline is an isolated FastAPI fixture representing the earlier request pattern. It waits for the same configured simulation duration as the Celery worker while keeping the request open. Its client deadline is 20 seconds. The queued scenario uses one separately registered fictional account per virtual user, authenticates during setup, then submits through the private API with a 10-second deadline. The queued test omits edge rate limiting to measure admission capacity. Edge behavior has separate bounded security evidence.

Run from the repository root with the main stack available.

```sh
docker compose --profile load up -d --no-deps sync-baseline
docker compose --profile load run --rm --no-deps -e PHASE=baseline k6 run /scripts/load.js
docker compose --profile load run --rm --no-deps -e PHASE=queued k6 run /scripts/load.js
docker compose --profile load stop sync-baseline
```

## Observed results

The tests used k6 0.57.0 on Docker Desktop with Docker Engine 29.10.2, a Linux x86-64 VM with 12 CPUs and approximately 7.6 GiB of memory, PostgreSQL 16 Alpine, Redis 7 Alpine, FastAPI on Python 3.12, and one Celery worker container with eight pool processes. The local configuration used a 60-second generation simulation. [Environment and queue observations](../evidence/load-queue-observations.json)

| Metric | Synchronous fixture | Queued API |
| --- | ---: | ---: |
| Concurrent users and submissions | 50 | 50 |
| Successful HTTP responses | 0 | 50 accepted (`202`) |
| Submission failures | 50 timeouts | 0 |
| Median client duration | 19,996 ms | 311 ms |
| p95 client duration | 19,997 ms | 406 ms |
| Successful submission throughput reported by k6 | 0/s | 7.30/s |

The queued throughput uses k6's full measured run duration, including registration and login setup. The submission scenario itself completed in about 0.4 seconds. The baseline reached its client deadline before any response completed, with roughly 2.50 attempted requests per second over that interval. These measurements report acceptance latency rather than video completion latency. Redis queue depth and delayed completion are reported separately from the k6 client observations. [Synchronous results](../evidence/load-baseline.json) · [Queued results](../evidence/load-queued.json)

The client timeout failed first in the synchronous fixture because each request waited for the full simulated generation. The queued design commits work and hands it to the dispatcher, moving the wait to the worker. Prometheus sampled a peak Redis queue depth of 42 and an oldest waiting job of 365.6 seconds. Queue depth and waiting age returned to zero. PostgreSQL recorded all 50 jobs as succeeded, with 50 charged ledger entries and no unsettled reservations in the batch. From the first job record to the final transition, the burst took about 429 seconds to finish. The single in-flight burst does not establish a sustainable arrival rate. [Queue observations](../evidence/load-queue-observations.json)
