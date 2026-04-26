from uuid import UUID, uuid4

import pytest

from apps.shared.db.models import Project


@pytest.fixture
async def paused_project(session, authed_client):
    me = (await authed_client.get("/api/auth/me")).json()
    user_id = UUID(me["id"])
    slug = f"wb-{uuid4().hex[:6]}"
    p = Project(
        slug=slug,
        display_name="WB",
        status="paused",
        channels_active=["x"],
        target_url="",
        owner_id=user_id,
    )
    session.add(p)
    await session.commit()
    return p


async def test_confirm_activates_project_and_writes_memory(
    authed_client, paused_project, tmp_path, monkeypatch
):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    from apps.shared.config import get_settings

    get_settings.cache_clear()
    slug = paused_project.slug
    (tmp_path / slug).mkdir(parents=True, exist_ok=True)
    (tmp_path / slug / "marketer.md").write_text("# Draft\n")
    new_md = f"# Marketer Memory: {slug}\n\n## Brand & Voice\n- Tone: casual\n"
    r = await authed_client.post(
        f"/api/projects/{slug}/onboarding/confirm",
        json={"content": new_md, "answers": {"tone": "casual", "icp_pains": "deadlines"}},
    )
    assert r.status_code == 200
    assert r.json()["ok"] is True
    assert (tmp_path / slug / "marketer.md").read_text() == new_md


async def test_confirm_404_for_unknown_project(authed_client):
    r = await authed_client.post(
        "/api/projects/no-such-project/onboarding/confirm",
        json={"content": "# x\n", "answers": {}},
    )
    assert r.status_code == 404
