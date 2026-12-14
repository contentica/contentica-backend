from datetime import datetime, timedelta, timezone
from functools import lru_cache
from secrets import token_urlsafe
from typing import Annotated

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pwdlib import PasswordHash
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from .config import IdentitySettings
from .db import Db
from .models import User
from .schemas import RegisterRequest, TokenOut, UserOut

router = APIRouter(tags=["auth"])
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")
password_hash = PasswordHash.recommended()
ALGORITHM = "HS256"


@lru_cache
def dummy_hash() -> str:
    return password_hash.hash(token_urlsafe())


def issue_token(user_id: int, settings: IdentitySettings) -> str:
    now = datetime.now(timezone.utc)
    claims = {
        "sub": str(user_id),
        "iat": now,
        "exp": now + timedelta(minutes=settings.token_ttl_minutes),
    }
    return jwt.encode(claims, settings.jwt_secret.get_secret_value(), algorithm=ALGORITHM)


def current_user(
    request: Request,
    token: Annotated[str, Depends(oauth2_scheme)],
    db: Db,
) -> User:
    unauthorized = HTTPException(401, "Неверный или просроченный токен", {"WWW-Authenticate": "Bearer"})
    settings: IdentitySettings = request.app.state.settings
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret.get_secret_value(),
            algorithms=[ALGORITHM],
            options={"require": ["sub", "iat", "exp"]},
        )
        user_id = int(payload["sub"])
    except (jwt.InvalidTokenError, ValueError, TypeError):
        raise unauthorized from None
    if not 0 < user_id <= 2_147_483_647:
        raise unauthorized
    user = db.get(User, user_id)
    if user is None:
        raise unauthorized
    return user


CurrentUser = Annotated[User, Depends(current_user)]


@router.post("/auth/register", response_model=UserOut, status_code=201)
def register(data: RegisterRequest, db: Db) -> User:
    statement = (
        insert(User)
        .values(
            email=data.email.casefold(),
            username=data.username,
            password_hash=password_hash.hash(data.password),
        )
        .on_conflict_do_nothing(index_elements=[User.email])
        .returning(User)
    )
    user = db.scalar(statement)
    if user is None:
        raise HTTPException(400, "Email уже занят")
    db.commit()
    return user


@router.post("/auth/login")
def login(
    request: Request,
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
    db: Db,
) -> TokenOut:
    invalid_credentials = HTTPException(401, "Неверный email или пароль", {"WWW-Authenticate": "Bearer"})
    if len(form.username) > 254 or "\x00" in form.username or len(form.password) > 256:
        raise invalid_credentials
    user = db.scalar(select(User).where(User.email == form.username.strip().casefold()))
    stored_hash = user.password_hash if user else dummy_hash()
    verified = password_hash.verify(form.password, stored_hash)
    if user is None or not verified:
        raise invalid_credentials
    return TokenOut(access_token=issue_token(user.id, request.app.state.settings))


@router.get("/users/me", response_model=UserOut)
def me(user: CurrentUser) -> User:
    return user
