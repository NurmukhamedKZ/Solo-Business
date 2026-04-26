from uuid import uuid4

import pytest

from apps.shared.db.models import Project


@pytest.mark.asyncio
async def test_can_insert_and_query_project(session):
    project = Project(
        slug=f"test-{uuid4().hex[:6]}",
        display_name="Test",
        status="active",
        channels_active=["x"],
    )
    session.add(project)
    await session.commit()

    fetched = await session.get(Project, project.id)
    assert fetched is not None
    assert fetched.slug == project.slug
