"""Idempotent bootstrap for the Plan 1 single-tenant project.

Run: `uv run python -m scripts.bootstrap_kbtu_project`
"""
import asyncio

from sqlalchemy import select

from apps.worker.mcp_client import MemoryStore
from apps.shared.config import get_settings
from apps.shared.db.models import Project
from apps.shared.db.session import _get_factory


SLUG = "kbtu-bot"
DISPLAY = "KBTU Telegram Bot"


_INITIAL_MD = """# Marketer Memory: kbtu-bot

## Brand & Voice
- Tone: casual, friendly, peer-to-peer
- Никогда не: formal, corporate, condescending
- Глоссарий: КБТУ, /start, подписка

## ICP
- Кто: студенты КБТУ 18-22, платят за бота
- Боли: подбор курсов, дедлайны, информация о расписании
- Где обитают: Telegram-каналы КБТУ, Instagram

## Content Strategy
- Pillars: учебные лайфхаки, фичи бота, success stories студентов
- Cadence: X — Mon/Wed/Fri 10:00
- Forbidden: politics, drama, anything off-topic

## Email Strategy
- (Email отложен на Plan 2 — не используется в Plan 1)

## Research Notes

## Competitors

## Calendar

## Decisions Log

## Performance Log
"""


async def main():
    s = get_settings()
    async with _get_factory()() as session:
        existing = (await session.execute(
            select(Project).where(Project.slug == SLUG)
        )).scalar_one_or_none()
        if existing is None:
            project = Project(
                slug=SLUG, display_name=DISPLAY,
                status="active", channels_active=["x"],
            )
            session.add(project)
            await session.commit()
            print(f"created project {SLUG}")
        else:
            print(f"project {SLUG} already exists")

    store = MemoryStore(data_dir=s.data_dir)
    md_path = s.data_dir / "projects" / SLUG / "marketer.md"
    if not md_path.exists():
        md_path.parent.mkdir(parents=True, exist_ok=True)
        md_path.write_text(_INITIAL_MD)
        print(f"wrote initial {md_path}")
    else:
        print(f"{md_path} already exists")


if __name__ == "__main__":
    asyncio.run(main())
