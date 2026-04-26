import hashlib

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select

from apps.shared.db.models import Click, UtmLink
from apps.shared.db.session import _get_factory


router = APIRouter()


@router.get("/r/{code}")
async def redirect(code: str, request: Request) -> RedirectResponse:
    async with _get_factory()() as session:
        link = (
            await session.execute(select(UtmLink).where(UtmLink.short_code == code))
        ).scalar_one_or_none()
        if link is None:
            raise HTTPException(404, "unknown short code")

        ip = request.client.host if request.client else "?"
        ip_hash = hashlib.sha256(ip.encode()).hexdigest()[:32]

        session.add(
            Click(
                utm_link_id=link.id,
                ip_hash=ip_hash,
                user_agent=request.headers.get("user-agent"),
                referrer=request.headers.get("referer"),
            )
        )
        await session.commit()

        return RedirectResponse(url=link.target_url, status_code=302)
