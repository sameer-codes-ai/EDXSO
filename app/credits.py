from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import CreditTransaction, Job, User


class InsufficientCredits(Exception):
    pass


class IdempotencyConflict(Exception):
    pass


def reserve_job(db: Session, user_id: str, key: str, description: str, cost: int) -> Job:
    user = db.execute(
        select(User).where(User.id == user_id).with_for_update()
        .execution_options(populate_existing=True)
    ).scalar_one()
    existing = db.scalar(select(Job).where(Job.user_id == user_id, Job.idempotency_key == key))
    if existing:
        if existing.description != description:
            raise IdempotencyConflict
        return existing
    if user.credits - user.reserved_credits < cost:
        raise InsufficientCredits

    job = Job(user_id=user_id, idempotency_key=key, description=description, credit_cost=cost)
    db.add(job)
    db.flush()
    user.reserved_credits += cost
    db.add(CreditTransaction(job_id=job.id, user_id=user_id, amount=cost))
    return job


def settle_job(db: Session, job: Job, *, successful: bool) -> None:
    # Callers hold the job lock before settling its unique ledger entry.
    entry = db.execute(select(CreditTransaction).where(CreditTransaction.job_id == job.id)).scalar_one()
    if entry.status != "reserved":
        return
    user = db.execute(select(User).where(User.id == job.user_id).with_for_update()).scalar_one()
    user.reserved_credits -= entry.amount
    if successful:
        user.credits -= entry.amount
    entry.status = "charged" if successful else "released"
    job.status = "succeeded" if successful else "failed"
