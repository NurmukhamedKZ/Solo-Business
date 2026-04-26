from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, field_validator
from sqlalchemy import select

from apps.dashboard.api.auth import (
    COOKIE_NAME,
    create_access_token,
    hash_password,
    require_user,
    verify_password,
)
from apps.shared.config import get_settings
from apps.shared.db.models import User
from apps.shared.db.session import _get_factory

router = APIRouter(prefix="/api/auth")


class AuthBody(BaseModel):
    email: str
    password: str

    @field_validator("password")
    @classmethod
    def password_min_length(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("password must be at least 8 characters")
        return v


def _set_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        secure=False,  # set to True in production (requires HTTPS)
        max_age=get_settings().jwt_expire_days * 86400,
        path="/",
    )


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(body: AuthBody, response: Response) -> dict:
    async with _get_factory()() as session:
        existing = (
            await session.execute(select(User).where(User.email == body.email))
        ).scalar_one_or_none()
        if existing:
            raise HTTPException(status.HTTP_409_CONFLICT, "email already registered")
        user = User(email=body.email, hashed_password=hash_password(body.password))
        session.add(user)
        await session.commit()
        await session.refresh(user)

    _set_cookie(response, create_access_token(user.id))
    return {"ok": True}


@router.post("/login")
async def login(body: AuthBody, response: Response) -> dict:
    async with _get_factory()() as session:
        user = (
            await session.execute(select(User).where(User.email == body.email))
        ).scalar_one_or_none()

    if user is None or not verify_password(body.password, user.hashed_password):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid credentials")

    _set_cookie(response, create_access_token(user.id))
    return {"ok": True}


@router.post("/logout")
async def logout(response: Response) -> dict:
    response.delete_cookie(key=COOKIE_NAME, path="/")
    return {"ok": True}


@router.get("/me")
async def me(user: User = Depends(require_user)) -> dict:
    return {"id": str(user.id), "email": user.email}
