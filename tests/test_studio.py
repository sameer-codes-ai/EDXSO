import os

import pytest
from fastapi.testclient import TestClient

os.environ.update(
    DATABASE_URL="sqlite:///file:studio_tests?mode=memory&cache=shared&uri=true&check_same_thread=false",
    JWT_SECRET="synthetic-test-jwt-secret-for-local-tests-only",
    ACCESS_TOKEN_EXPIRE_MINUTES="60",
    GENERATION_COST="10",
    REDIS_URL="redis://redis:6379/0",
)

from app import dispatcher, tasks
from app.database import Base, SessionLocal, engine
from app.main import app
from app.models import CreditTransaction, Job, now
from app.settings import MAX_ATTEMPTS, RUNNING_LEASE_SECONDS
from datetime import timedelta
from sqlalchemy import select


@pytest.fixture
def client():
    Base.metadata.drop_all(engine)
    with TestClient(app) as client:
        yield client


def account(client, name):
    email = f"{name}@example.com"
    password = "synthetic-test-password"
    response = client.post("/api/register", json={"email": email, "password": password})
    assert response.status_code == 201
    login = client.post("/api/login", data={"username": email, "password": password})
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def submit(client, authorization, key="first", description="Fictional product ad"):
    return client.post("/api/generate", headers={**authorization, "Idempotency-Key": key},
                       json={"description": description})


def balance(client, authorization):
    return client.get("/api/credits", headers=authorization).json()


def test_success_charges_once_and_only_owner_can_read(client, monkeypatch):
    owner = account(client, "owner")
    other = account(client, "other")
    first = submit(client, owner)
    assert first.status_code == 202
    job_id = first.json()["id"]
    assert first.headers["Location"] == f"/api/jobs/{job_id}"
    assert first.headers["X-Request-ID"]
    assert submit(client, owner).json()["id"] == job_id
    assert submit(client, owner, description="Another fictional ad").status_code == 409
    assert client.get(f"/api/jobs/{job_id}", headers=other).status_code == 404
    assert client.get(f"/api/jobs/{job_id}").status_code == 401
    assert balance(client, owner) == {"balance": 100, "reserved": 10, "available": 90}
    monkeypatch.setattr(tasks, "simulate_generation", lambda: None)
    tasks.generate.run(job_id)
    tasks.generate.run(job_id)
    assert client.get(f"/api/jobs/{job_id}", headers=owner).json()["attempts"] == 1
    assert balance(client, owner) == {"balance": 90, "reserved": 0, "available": 90}


def test_retry_then_release(client, monkeypatch):
    owner = account(client, "retry")
    job_id = submit(client, owner).json()["id"]

    def fail():
        raise RuntimeError("Synthetic generation error")

    monkeypatch.setattr(tasks, "simulate_generation", fail)
    for _ in range(MAX_ATTEMPTS - 1):
        tasks.generate.run(job_id)
        assert balance(client, owner)["reserved"] == 10
    tasks.generate.run(job_id)
    assert client.get(f"/api/jobs/{job_id}", headers=owner).json()["status"] == "failed"
    assert balance(client, owner) == {"balance": 100, "reserved": 0, "available": 100}
    with SessionLocal() as db:
        assert db.scalar(select(CreditTransaction).where(CreditTransaction.job_id == job_id)).status == "released"


def test_dispatch_failure_and_abandoned_job(client, monkeypatch):
    owner = account(client, "abandoned")
    job_id = submit(client, owner).json()["id"]

    def broker_down(*args, **kwargs):
        raise ConnectionError("Synthetic broker failure")

    monkeypatch.setattr(dispatcher.celery, "send_task", broker_down)
    with pytest.raises(ConnectionError):
        dispatcher.dispatch_jobs()
    assert client.get(f"/api/jobs/{job_id}", headers=owner).json()["status"] == "pending"
    sent = []
    monkeypatch.setattr(dispatcher.celery, "send_task", lambda _, *, args, **kwargs: sent.extend(args))
    dispatcher.dispatch_jobs()
    assert sent == [job_id]
    with SessionLocal.begin() as db:
        job = db.get(Job, job_id)
        job.status = "running"
        job.attempts = MAX_ATTEMPTS
        job.updated_at = now() - timedelta(seconds=RUNNING_LEASE_SECONDS + 1)
    dispatcher.dispatch_jobs()
    assert client.get(f"/api/jobs/{job_id}", headers=owner).json()["status"] == "failed"
    assert balance(client, owner)["available"] == 100


def test_credit_floor_and_public_demo_confirmation(client):
    owner = account(client, "credits")
    for index in range(10):
        assert submit(client, owner, key=f"job-{index}").status_code == 202
    assert submit(client, owner, key="too-many").status_code == 409
    assert balance(client, owner) == {"balance": 100, "reserved": 100, "available": 0}
    assert client.get("/api/demo").status_code == 403
    assert client.post("/api/demo/challenge", json={"confirmed": False}).status_code == 400
    result = client.post("/api/demo/challenge", json={"confirmed": True})
    assert "HttpOnly" in result.headers["Set-Cookie"]
    assert client.get("/api/demo").status_code == 200
