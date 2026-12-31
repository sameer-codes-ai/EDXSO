from datetime import timedelta

import jwt
from fastapi import APIRouter, Cookie, HTTPException, Response

from app.auth import ALGORITHM, SECRET
from app.models import now
from app.schemas import DemoChallenge

router = APIRouter(prefix="/api/demo", tags=["public demo"])
AUDIENCE = "adstudio-demo"
COOKIE = "studio_demo"


@router.post("/challenge")
def demo_challenge(data: DemoChallenge, response: Response):
    if not data.confirmed:
        raise HTTPException(400, "Confirmation required")
    token = jwt.encode({"aud": AUDIENCE, "exp": now() + timedelta(minutes=5)}, SECRET, algorithm=ALGORITHM)
    response.set_cookie(COOKIE, token, max_age=300, httponly=True, samesite="strict", path="/api/demo")
    response.headers["Cache-Control"] = "no-store"
    return {"status": "confirmed"}


@router.get("")
def demo_catalog(response: Response, studio_demo: str | None = Cookie(default=None)):
    try:
        jwt.decode(studio_demo or "", SECRET, algorithms=[ALGORITHM], audience=AUDIENCE,
                   options={"require": ["exp", "aud"]})
    except jwt.InvalidTokenError:
        raise HTTPException(403, "Complete the demo confirmation first")
    response.headers["Cache-Control"] = "no-store"
    return {"examples": ["Ceramic mug with a morning-light reveal", "Trail sneakers in a studio product spin",
                         "Desk lamp with a warm evening transition"]}
