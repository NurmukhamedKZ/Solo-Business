"""One-time migration: seed ProjectMemory rows from existing marketer.md files.

Usage:
    uv run python -m scripts.migrate_markdown_to_postgres
"""
import asyncio
import re
from pathlib import Path

from sqlalchemy import select

from apps.shared.config import get_settings
from apps.shared.db.memory_service import append_decision, upsert_memory
from apps.shared.db.models import Project
from apps.shared.db.session import _get_factory

_DECISION_RE = re.compile(
    r"-\s+(?P<date>\d{4}-\d{2}-\d{2})\s+(?P<decision>APPROVE|REJECT)\s+\[.*?\]:\s+(?P<topic>.+?):\s+(?P<reason>.+)",
    re.IGNORECASE,
)


async def migrate():
    data_dir = get_settings().data_dir
    projects_dir = data_dir / "projects"
    if not projects_dir.exists():
        print(f"No projects directory at {projects_dir} — nothing to migrate.")
        return

    async with _get_factory()() as session:
        for slug_dir in sorted(projects_dir.iterdir()):
            md_path = slug_dir / "marketer.md"
            if not md_path.exists():
                continue
            slug = slug_dir.name
            proj = (
                await session.execute(select(Project).where(Project.slug == slug))
            ).scalar_one_or_none()
            if proj is None:
                print(f"  SKIP {slug} — no matching project in DB")
                continue

            content = md_path.read_text(encoding="utf-8")
            await upsert_memory(session, proj.id, content=content)
            print(f"  OK   {slug} — memory upserted ({len(content)} chars)")

            for line in content.splitlines():
                m = _DECISION_RE.match(line.strip())
                if m:
                    await append_decision(
                        session,
                        proj.id,
                        topic=m.group("topic").strip(),
                        decision=m.group("decision").lower(),
                        reason=m.group("reason").strip(),
                    )
            await session.commit()

    print("Migration complete.")


if __name__ == "__main__":
    asyncio.run(migrate())
