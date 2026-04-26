import secrets
import string
from datetime import datetime
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse
from uuid import UUID

from fastmcp import FastMCP
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from apps.shared.db.models import Click, UtmLink
from apps.shared.db.session import _get_factory

_ALPHABET = string.ascii_letters + string.digits


def _gen_code(n: int = 6) -> str:
    return "".join(secrets.choice(_ALPHABET) for _ in range(n))


def build_target_url(target_url: str, *, source: str, medium: str, campaign: str) -> str:
    parsed = urlparse(target_url)
    params = dict(parse_qsl(parsed.query))
    params.update({"utm_source": source, "utm_medium": medium, "utm_campaign": campaign})
    return urlunparse(parsed._replace(query=urlencode(params)))


async def create_short(
    session: AsyncSession,
    *,
    project_id: UUID,
    target_url: str,
    source: str,
    medium: str,
    campaign: str,
    draft_id: UUID | None = None,
) -> UtmLink:
    target_with_utm = build_target_url(target_url, source=source, medium=medium, campaign=campaign)
    for _ in range(8):
        code = _gen_code()
        link = UtmLink(
            project_id=project_id,
            draft_id=draft_id,
            short_code=code,
            target_url=target_with_utm,
            utm_source=source,
            utm_medium=medium,
            utm_campaign=campaign,
        )
        session.add(link)
        try:
            await session.commit()
            return link
        except IntegrityError:
            await session.rollback()
            continue
    raise RuntimeError("Could not allocate unique short_code in 8 tries")


async def get_clicks(session: AsyncSession, utm_link_id: UUID, *, since: datetime) -> int:
    result = await session.execute(
        select(func.count(Click.id)).where(Click.utm_link_id == utm_link_id, Click.ts >= since)
    )
    return int(result.scalar() or 0)


# FastMCP wrapper
mcp = FastMCP("shortener-utm")


@mcp.tool
async def mcp_create_short(
    project_id: str,
    target_url: str,
    source: str,
    medium: str,
    campaign: str,
    draft_id: str | None = None,
) -> dict:
    pid = UUID(project_id)
    did = UUID(draft_id) if draft_id else None
    async with _get_factory()() as s:
        link = await create_short(
            s,
            project_id=pid,
            target_url=target_url,
            source=source,
            medium=medium,
            campaign=campaign,
            draft_id=did,
        )
        return {
            "id": str(link.id),
            "short_code": link.short_code,
            "target_url": link.target_url,
        }


@mcp.tool
async def mcp_get_clicks(utm_link_id: str, since_iso: str) -> dict:
    from datetime import datetime

    since = datetime.fromisoformat(since_iso)
    async with _get_factory()() as s:
        n = await get_clicks(s, UUID(utm_link_id), since=since)
        return {"clicks": n}


if __name__ == "__main__":
    mcp.run()
