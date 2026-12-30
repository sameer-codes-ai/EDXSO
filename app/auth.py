import os
import jwt

from datetime import datetime, timedelta, timezone
from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer

from pwdlib import PasswordHash
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User

SECRET= os.environ["JWT_SECRET"]
ALGORITHM="HS256"

password_hash= PasswordHash.recommended()

oauth2_scheme= OAuth2PasswordBearer(
    tokenUrl="/api/login"
)

def hash_password(password):
    return password_hash.hash(password)

def verify_password(password, hashed):
    return password_hash.verify(password, hashed)

def create_token(user_id):
    expiration=datetime.now(timezone.utc)+ timedelta(
        minutes=int(
            os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES","60")
        )
    )

    return jwt.encode(
        {"sub":user_id, "exp":expiration},
        SECRET,
        algorithm=ALGORITHM
    )

def get_current_user(
        token: str= Depends(oauth2_scheme),
        db: Session= Depends(get_db)
):
    try:
        payload= jwt.decode(
            token,
            SECRET,
            algorithms=[ALGORITHM],
            options={"require":["sub","exp"]}
        )

        user_id = payload["sub"]
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token"
        )

    user= db.get(User, user_id)

    if not user:
        raise HTTPException(
            status_code=401,
            detail="Invalid user"
        )

    return user