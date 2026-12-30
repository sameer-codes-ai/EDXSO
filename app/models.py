from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import(
    Column, Integer, String, Text, ForeignKey, DateTime, UniqueConstraint, CheckConstraint
)

from app.database import Base

def new_id():
    return str(uuid4())

def now():
    return datetime.now(timezone.utc)

class User(Base):
    __tablename__="users"
    id=Column(String(36), primary_key=True, default=new_id)
    email=Column(String(255), unique=True, nullable=False)
    password_hash=Column(String(255), nullable=False)

    credits= Column(Integer, default=100, nullable=False)
    reserved_credits=Column(Integer, default=0, nullable=False)

    __table_args__=(
        CheckConstraint("credits>=0"),
        CheckConstraint("reserved_credits >= 0"),
        CheckConstraint("reserved_credits<=credits")
    )

class Job(Base):
    __tablename__="jobs"

    id=Column(String(36), primary_key=True, default=new_id)
    user_id=Column(
        String(36),
        ForeignKey("users.id"),
        nullable=False,
        index=True
    )

    description= Column(Text, nullable=False)
    status=Column(String(20), default="pending")
    credit_cost=Column(Integer, nullable=False)

    idempotency_key= Column(String(100), nullable=False)

    attempts= Column(Integer, default=0)
    created_at=Column(DateTime(timezone=True), default=now)
    updated_at=Column(
        DateTime(timezone=True),
        default=now,
        onupdate=now
    )

    __table_args__=(
        UniqueConstraint("user_id","idempotency_key"),
    )


class CreditTransaction(Base):
    __tablename__="credit_transactions"

    id=Column(String(36), primary_key=True, default=new_id)
    job_id=Column(
        String(36),
        ForeignKey("jobs.id"),
        unique=True,
        nullable=False
    )

    user_id=Column(
        String(36),
        ForeignKey("users.id"),
        nullable=False
    )

    amount=Column(Integer, nullable=False)
    status= Column(String(20), default="reserved")