import os
from time import sleep

from celery.exceptions import SoftTimeLimitExceeded
from sqlalchemy import select

from app.celery_app import celery
from app.credits import settle_job
from app.database import SessionLocal
from app.models import Job
from app.settings import GENERATION_SECONDS, MAX_ATTEMPTS
from app.telemetry import event


def simulate_generation() -> None:
    sleep(GENERATION_SECONDS)
    if os.getenv("SIMULATE_GENERATION_FAILURE") == "1":
        raise RuntimeError("Simulated generation error")


@celery.task(name="studio.generate")
def generate(job_id: str) -> None:
    with SessionLocal.begin() as db:
        job = db.scalar(select(Job).where(Job.id == job_id).with_for_update())
        if not job or job.status not in ("pending", "queued"):
            return
        job.status = "running"
        job.attempts += 1
        attempt = job.attempts
    event("job_started", job_id=job_id, attempt=attempt)

    succeeded = False
    try:
        simulate_generation()
        succeeded = True
    except (RuntimeError, SoftTimeLimitExceeded) as error:
        event("generation_error", job_id=job_id, attempt=attempt, error_type=type(error).__name__)

    with SessionLocal.begin() as db:
        job = db.scalar(select(Job).where(Job.id == job_id).with_for_update())
        if not job or job.status != "running" or job.attempts != attempt:
            return
        if succeeded or attempt >= MAX_ATTEMPTS:
            settle_job(db, job, successful=succeeded)
        else:
            job.status = "pending"
        status = job.status
    event("job_transition", job_id=job_id, attempt=attempt, status=status)
