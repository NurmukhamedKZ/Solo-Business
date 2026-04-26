from fastapi import Header, HTTPException, status

from apps.shared.config import get_settings


async def require_bearer(authorization: str | None = Header(default=None)) -> None:
    if authorization is None or not authorization.startswith("Bearer "):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "missing bearer token")
    token = authorization.removeprefix("Bearer ").strip()
    if token != get_settings().dashboard_auth_token:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid token")
