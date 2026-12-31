# System architecture

```mermaid
flowchart LR
    Browser[Browser and same-origin web client]
    subgraph Edge[Loopback exposed edge]
        Nginx[Nginx · static frontend, route policy and rate limits]
    end
    subgraph App[Private Compose network]
        API[FastAPI · identity, job admission and status]
        Dispatch[Dispatcher · database-backed queue handoff and recovery]
        Worker[Celery worker · simulated video generation]
        Seed[Bootstrap · schema and runtime database permissions]
        Redis[(Redis · Celery queue and heartbeat)]
        PG[(PostgreSQL · users, jobs and credit ledger)]
        Probe[Synthetic frontend route probe]
        Prom[Prometheus · metrics and alert rules]
        Grafana[Grafana · operations dashboard]
    end
    Browser -->|HTTP loopback in demo| Nginx
    Nginx -->|Allowed API routes| API
    API -->|Commit jobs and reserve credits| PG
    Dispatch -->|Lock pending jobs and reconcile leases| PG
    Dispatch -->|Publish job IDs| Redis
    Redis -->|Deliver queued jobs| Worker
    Worker -->|Update job and settle ledger| PG
    Seed -->|Initial DDL and grants| PG
    Prom -->|Scrape API| API
    Prom -->|Scrape journey| Probe
    Probe -->|Read frontend config and check route| Nginx
    Grafana -->|Query metrics| Prom
```

## Credit and queue transaction

The API locks the account row before checking available credits and the scoped idempotency key. It commits the job, the reservation, and the ledger entry together. A dispatcher polls PostgreSQL every two seconds. Each pass holds row locks while handing job IDs to Redis. This arrangement gives PostgreSQL a durable record of work even if Redis is unreachable during submission. A worker claims a job under its row lock and records the attempt before releasing the lock and sleeping. The same lock protects settlement, with the recorded attempt number fencing a late worker whose lease expired.

A stale queued message is eligible for republishing after five minutes. A running lease is 150 seconds, beyond the 120-second hard worker timeout. Failed attempts reenter the queue until the third attempt. The reconciler releases expired reservations when an abandoned job exceeds its retry budget or admission age. Redis delivery is at least once. The unique per-job ledger entry and guarded worker transitions make credit settlement occur once.

## Security boundaries

```mermaid
flowchart TB
    subgraph Internet[Untrusted client boundary]
        User[Browser · fictional users and demo visitors]
        Automation[Automated traffic]
    end
    subgraph DMZ[Edge boundary]
        Static[Static files and same-origin config]
        Gate[Route and method allowlist · body cap · per-IP rate limiting]
    end
    subgraph Service[Application identities]
        Guard[Token validation and owner-scoped job query]
        Runtime[API · worker · dispatcher]
        Init[One-time bootstrap · admin login]
    end
    subgraph Data[Private data and operational boundary]
        Tables[(Restricted database role · exact table grants)]
        Broker[(Redis · no host port)]
        Admin[Loopback-only monitoring]
    end
    User --> Static
    User --> Gate
    Automation --> Gate
    Gate --> Guard --> Runtime
    Init -->|Schema and role provisioning| Tables
    Runtime -->|Select, insert, update| Tables
    Runtime -->|Publish or consume job IDs| Broker
    Runtime -->|Bounded metrics| Admin
```

The application runtime never receives the database administrator password. The private API and broker are reachable by services on the Compose network, so network access to that network is a privileged position. PostgreSQL provides table grants and the API enforces ownership. This demo uses PostgreSQL rather than Supabase and has no object storage, uploads, administrative API, or real generation provider.
