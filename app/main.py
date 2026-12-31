from contextlib import asynccontextmanager
from typing import Annotated
from uuid import UUID

from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response
from fastapi.security import OAuth2PasswordRequestForm

from redis.exceptions import RedisError
from sqlalchemy import select, text
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.credits import IdempotencyConflict, InsufficientCredits, reserve_job
from app.database import Base, engine, get_db
from app.demo import router as demo_router
from app.models import Job, User
from app.schemas import GenerateRequest, JobResponse, RegisterRequest
from app.settings import GENERATION_COST
from app.telemetry import event, instrument, redis_client

from app.auth import (
    hash_password,
    verify_password,
    create_token,
    get_current_user
)

@asynccontextmanager
async def lifespan(app: FastAPI):
    if engine.dialect.name == "sqlite":
        Base.metadata.create_all(bind=engine)
    with engine.connect() as connection:
        connection.execute(text("SELECT id FROM users LIMIT 0"))
    yield

app= FastAPI(
    title="Secure AI Video Studio",
    version="1.0.0.0",
    lifespan=lifespan
)
instrument(app)
app.include_router(demo_router)

@app.get("/")

def home():
    return {
        "message":"AI Video Studio API is running"
    }

@app.get("/health")
def health():
    return {
        "status":"healthy"
    }


@app.get("/api/ready")
def ready(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        redis_client.ping()
    except (SQLAlchemyError, RedisError):
        raise HTTPException(503, "A required service is unavailable")
    return {"status": "ready"}

@app.post("/api/register", status_code=201)
def register(
    data: RegisterRequest,
    db: Session= Depends(get_db)
):
    user= User(
        email= data.email.lower(),
        password_hash=hash_password(data.password)
    )

    db.add(user)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Email already registered")

    db.refresh(user)

    return {
        "id":user.id,
        "email":user.email,
        "credits":user.credits
    }

@app.post("/api/login")
def login(
    form: OAuth2PasswordRequestForm= Depends(),
    db: Session= Depends(get_db)
):
    user= db.query(User).filter(
        User.email == form.username.lower()
    ).first()

    if not user or not verify_password(
        form.password,
        user.password_hash
    ):
        raise HTTPException(401, "Invalid Credentials")

    return {
        "access_token": create_token(user.id),
        "token_type":"bearer"
    }

@app.get("/api/credits")
def get_credits(
    user: User= Depends(get_current_user)
):
    return {
        "balance": user.credits,
        "reserved":user.reserved_credits,
        "available":user.credits-user.reserved_credits
    }


@app.post("/api/generate", status_code=202, response_model=JobResponse)
def generate_video(
    data: GenerateRequest,
    request: Request,
    response: Response,
    key: Annotated[str, Header(alias="Idempotency-Key", min_length=1, max_length=100, pattern=r"^[A-Za-z0-9._:-]+$")],
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        job = reserve_job(db, user.id, key, data.description, GENERATION_COST)
        db.commit()
    except InsufficientCredits:
        raise HTTPException(409, "Insufficient available credits")
    except IdempotencyConflict:
        raise HTTPException(409, "Idempotency key already used for a different request")
    response.headers["Location"] = f"/api/jobs/{job.id}"
    event("job_accepted", request_id=request.state.request_id, job_id=job.id)
    return job


@app.get("/api/jobs/{job_id}", response_model=JobResponse)
def job_status(
    job_id: UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    job = db.scalar(select(Job).where(Job.id == str(job_id), Job.user_id == user.id))
    if job is None:
        raise HTTPException(404, "Job not found")
    return job
