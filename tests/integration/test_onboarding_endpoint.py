from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient

from apps.shared.db.models import Project


@pytest.fixture
async def client(monkeypatch, tmp_path):
    monkeypatch.setenv("DASHBOARD_AUTH_TOKEN", "secret")
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    from apps.shared.config import get_settings
    get_settings.cache_clear()
    from apps.dashboard.api.main import app
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c
    get_settings.cache_clear()


@pytest.fixture
async def paused_project(session):
    slug = f"wb-{uuid4().hex[:6]}"
    p = Project(slug=slug, display_name="WB", status="paused",
                channels_active=["x"], target_url="")
    session.add(p)
    await session.commit()
    return p


async def test_confirm_activates_project_and_writes_memory(client, paused_project, tmp_path):
    slug = paused_project.slug
    (tmp_path / slug).mkdir(parents=True, exist_ok=True)
    (tmp_path / slug / "marketer.md").write_text("# Draft\n")
    new_md = f"# Marketer Memory: {slug}\n\n## Brand & Voice\n- Tone: casual\n"
    r = await client.post(
        f"/api/projects/{slug}/onboarding/confirm",
        json={"content": new_md, "answers": {"tone": "casual", "icp_pains": "deadlines"}},
        headers={"Authorization": "Bearer secret"},
    )
    assert r.status_code == 200
    assert r.json()["ok"] is True
    assert (tmp_path / slug / "marketer.md").read_text() == new_md


async def test_confirm_404_for_unknown_project(client):
    r = await client.post(
        "/api/projects/no-such-project/onboarding/confirm",
        json={"content": "# x\n", "answers": {}},
        headers={"Authorization": "Bearer secret"},
    )
    assert r.status_code == 404
