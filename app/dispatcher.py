from datetime import timedelta
from time import monotonic, sleep

from sqlalchemy import and_, or_, select

from app.celery_app import celery
from app.credits import settle_job
from app.database import SessionLocal
from app.models import Job, now
from app.settings import MAX_ATTEMPTS, MAX_JOB_AGE_SECONDS, QUEUE_LEASE_SECONDS, RUNNING_LEASE_SECONDS
from app.telemetry import event, redis_client


def dispatch_jobs() -> None:
    current = now()
    expiry = current - timedelta(seconds=MAX_JOB_AGE_SECONDS)
    queue_lease = current - timedelta(seconds=QUEUE_LEASE_SECONDS)
    running_lease = current - timedelta(seconds=RUNNING_LEASE_SECONDS)
    with SessionLocal.begin() as db:
        available = db.scalars(select(Job).where(or_(
            Job.status == "pending",
            and_(Job.status == "queued", or_(Job.updated_at < queue_lease, Job.created_at < expiry)),
            and_(Job.status == "running", Job.updated_at < running_lease),
        )).order_by(Job.created_at).limit(100).with_for_update(skip_locked=True)).all()
        for job in available:
            created = job.created_at
            if created.tzinfo is None:
                created = created.replace(tzinfo=current.tzinfo)
            if created < expiry or job.attempts >= MAX_ATTEMPTS:
                settle_job(db, job, successful=False)
                event("job_expired", job_id=job.id, attempts=job.attempts)
                continue
            # A rolled-back publish can redeliver. The worker obtains the same job lock before claiming it.
            celery.send_task("studio.generate", args=(job.id,), retry=False)
            job.status = "queued"
            job.updated_at = current
            event("job_queued", job_id=job.id)


def run() -> None:
    next_probe = 0.0
    while True:
        try:
            dispatch_jobs()
        except Exception as error:
            event("dispatch_error", error_type=type(error).__name__)
        if monotonic() >= next_probe:
            next_probe = monotonic() + 10
            try:
                if celery.control.inspect(timeout=1).ping():
                    redis_client.set("studio:worker:up", "1", ex=25)
            except Exception as error:
                event("worker_probe_error", error_type=type(error).__name__)
        sleep(2)


if __name__ == "__main__":
    run()
