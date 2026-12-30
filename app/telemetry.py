import json
import logging
import os
import time
from datetime import datetime, timezone
from uuid import uuid4

from fastapi import FastAPI, Request
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest
from redis import Redis
from redis.exceptions import RedisError
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from starlette.responses import Response

from app.database import SessionLocal
from app.models import Job, now

log = logging.getLogger("adstudio")
logging.basicConfig(level=logging.INFO, format="%(message)s")
requests_total = Counter("studio_http_requests", "Completed API requests", ("method", "route", "status"))
duration = Histogram("studio_http_request_duration_seconds", "API request duration", ("route",))
jobs = Gauge("studio_jobs", "Jobs stored in PostgreSQL", ("status",))
oldest = Gauge("studio_oldest_pending_seconds", "Age of the oldest pending or queued job")
queue = Gauge("studio_queue_depth", "Messages waiting in the generation queue")
worker = Gauge("studio_worker_up", "At least one Celery worker responded recently")
dependencies = Gauge("studio_dependency_up", "Dependency availability", ("name",))
redis_client = Redis.from_url(os.getenv("REDIS_URL", "redis://redis:6379/0"), socket_connect_timeout=1, socket_timeout=1)


def event(name: str, **fields) -> None:
    log.info(json.dumps({"time": datetime.now(timezone.utc).isoformat(), "event": name, **fields}))


def instrument(app: FastAPI) -> None:
    @app.middleware("http")
    async def record_request(request: Request, call_next):
        if request.url.path == "/metrics":
            return await call_next(request)
        request.state.request_id = uuid4().hex
        started = time.monotonic()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            response.headers["X-Request-ID"] = request.state.request_id
            return response
        finally:
            route = getattr(request.scope.get("route"), "path", "unmatched")
            elapsed = time.monotonic() - started
            requests_total.labels(request.method, route, status).inc()
            duration.labels(route).observe(elapsed)
            event("request", request_id=request.state.request_id, method=request.method,
                  route=route, status=status, duration_ms=round(elapsed * 1000, 1))

    @app.get("/metrics", include_in_schema=False)
    def metrics():
        try:
            with SessionLocal() as db:
                counts = dict(db.execute(select(Job.status, func.count()).group_by(Job.status)).all())
                for status in ("pending", "queued", "running", "succeeded", "failed"):
                    jobs.labels(status).set(counts.get(status, 0))
                pending_since = db.scalar(select(func.min(Job.created_at)).where(Job.status.in_(("pending", "queued"))))
                if pending_since and pending_since.tzinfo is None:
                    pending_since = pending_since.replace(tzinfo=timezone.utc)
                oldest.set((now() - pending_since).total_seconds() if pending_since else 0)
            dependencies.labels("postgres").set(1)
        except SQLAlchemyError:
            dependencies.labels("postgres").set(0)
        try:
            queue.set(redis_client.llen("generation"))
            worker.set(int(redis_client.exists("studio:worker:up")))
            dependencies.labels("redis").set(1)
        except RedisError:
            dependencies.labels("redis").set(0)
            worker.set(0)
        return Response(generate_latest(), headers={"Content-Type": CONTENT_TYPE_LATEST})
