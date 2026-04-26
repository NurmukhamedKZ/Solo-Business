# Memory: Markdown → PostgreSQL Migration Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace all filesystem markdown memory with PostgreSQL so the marketer agent works across machines, projects, and deployments without requiring a local `data/` directory.

**Architecture:** Add two new tables — `project_memory` (one row per project, stores the markdown blob) and `decision_log` (structured rows for approve/reject decisions). A `memory_service.py` module handles all DB reads/writes. The REST API response format (`{ content, updated_at }`) stays identical so the frontend needs zero changes. `load_context_node` queries both tables and assembles the LLM context string. The `memory_markdown` MCP server is replaced with a postgres-backed version.

**Tech Stack:** SQLAlchemy 2.0 async, Alembic, FastMCP, pytest-asyncio

---

## File Map

| Action | Path | Responsibility |
|--------|------|----------------|
| Modify | `apps/shared/db/models.py` | Add `ProjectMemory`, `DecisionLog` ORM models |
| Create | `alembic/versions/002_project_memory_postgres.py` | Schema migration |
| Create | `apps/shared/db/memory_service.py` | All DB reads/writes for memory + decisions |
| Modify | `apps/worker/nodes/load_context.py` | Query DB instead of reading file |
| Modify | `apps/worker/nodes/research.py` | Remove `MemoryStore.append_section` call |
| Modify | `apps/dashboard/api/memory.py` | Serve memory from DB |
| Modify | `apps/dashboard/api/drafts.py` | Write `DecisionLog` row on reject |
| Modify | `apps/worker/mcp_client.py` | Remove `MemoryStore` import |
| Modify | `apps/mcp_servers/memory_markdown/server.py` | Replace filesystem with DB |
| Create | `scripts/migrate_markdown_to_postgres.py` | One-time seed from existing .md files |
| Rewrite | `tests/unit/test_memory_service.py` (was `test_memory_markdown.py`) | Unit tests for memory_service |
| Rewrite | `tests/unit/test_load_context_node.py` | Use DB fixture instead of tmp_path |
| Modify | `tests/integration/test_memory_endpoint.py` | Remove filesystem setup |
| Modify | `tests/integration/test_approve_reject_endpoints.py` | Assert DB row instead of file |
| Add | `tests/conftest.py` | `_FACTORY_TARGETS` entry for memory_service |

---

## Task 1: Add ORM Models

**Files:**
- Modify: `apps/shared/db/models.py`

- [ ] **Step 1: Add `ProjectMemory` and `DecisionLog` to models.py**

Open `apps/shared/db/models.py` and append these two classes at the bottom:

```python
class ProjectMemory(Base):
    __tablename__ = "project_memory"

    project_id: Mapped[UUID] = mapped_column(
        ForeignKey("projects.id"), primary_key=True
    )
    content: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class DecisionLog(Base):
    __tablename__ = "decision_log"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(ForeignKey("projects.id"), nullable=False)
    draft_id: Mapped[UUID | None] = mapped_column(ForeignKey("drafts.id"), nullable=True)
    topic: Mapped[str] = mapped_column(Text, nullable=False)
    decision: Mapped[str] = mapped_column(String(16), nullable=False)  # "approved" | "rejected"
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
```

- [ ] **Step 2: Commit**

```bash
git add apps/shared/db/models.py
git commit -m "feat: add ProjectMemory and DecisionLog ORM models"
```

---

## Task 2: Alembic Migration

**Files:**
- Create: `alembic/versions/002_project_memory_postgres.py`

- [ ] **Step 1: Create the migration file**

Create `alembic/versions/002_project_memory_postgres.py`:

```python
"""replace markdown memory with postgres tables

Revision ID: 002
Revises: 001
Create Date: 2026-04-26
"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "002"
down_revision = "001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "project_memory",
        sa.Column(
            "project_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("projects.id"),
            primary_key=True,
        ),
        sa.Column("content", sa.Text(), nullable=False, server_default=""),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )

    op.create_table(
        "decision_log",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "project_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("projects.id"),
            nullable=False,
        ),
        sa.Column(
            "draft_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("drafts.id"),
            nullable=True,
        ),
        sa.Column("topic", sa.Text(), nullable=False),
        sa.Column("decision", sa.String(16), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_table("decision_log")
    op.drop_table("project_memory")
```

- [ ] **Step 2: Apply migration**

```bash
uv run alembic upgrade head
```

Expected: `Running upgrade 001 -> 002, replace markdown memory with postgres tables`

- [ ] **Step 3: Commit**

```bash
git add alembic/versions/002_project_memory_postgres.py
git commit -m "feat: alembic migration 002 — project_memory and decision_log tables"
```

---

## Task 3: Memory Service

**Files:**
- Create: `apps/shared/db/memory_service.py`
- Create: `tests/unit/test_memory_service.py`

The service is the single place all DB memory reads/writes go through. It has no HTTP or LangGraph dependencies.

- [ ] **Step 1: Write the failing tests**

Create `tests/unit/test_memory_service.py`:

```python
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from apps.shared.db.memory_service import (
    append_decision,
    build_llm_context,
    get_decisions,
    get_memory,
    upsert_memory,
)
from apps.shared.db.models import Project, User


@pytest.fixture
async def project(session: AsyncSession) -> Project:
    u = User(email=f"ms-{uuid4().hex[:6]}@test.com", hashed_password="x")
    session.add(u)
    await session.flush()
    p = Project(
        slug=f"ms-{uuid4().hex[:6]}",
        display_name="Test",
        status="active",
        channels_active=["x"],
        owner_id=u.id,
    )
    session.add(p)
    await session.flush()
    return p


async def test_get_memory_returns_none_when_missing(session: AsyncSession, project: Project):
    result = await get_memory(session, project.id)
    assert result is None


async def test_upsert_creates_row(session: AsyncSession, project: Project):
    await upsert_memory(session, project.id, content="## Brand & Voice\n- casual\n")
    result = await get_memory(session, project.id)
    assert result is not None
    assert "casual" in result.content


async def test_upsert_updates_existing(session: AsyncSession, project: Project):
    await upsert_memory(session, project.id, content="v1")
    await upsert_memory(session, project.id, content="v2")
    result = await get_memory(session, project.id)
    assert result.content == "v2"


async def test_append_decision_creates_row(session: AsyncSession, project: Project):
    await append_decision(
        session, project.id, topic="Test post", decision="rejected", reason="too formal"
    )
    rows = await get_decisions(session, project.id, limit=10)
    assert len(rows) == 1
    assert rows[0].topic == "Test post"
    assert rows[0].decision == "rejected"
    assert rows[0].reason == "too formal"


async def test_get_decisions_respects_limit(session: AsyncSession, project: Project):
    for i in range(5):
        await append_decision(session, project.id, topic=f"t{i}", decision="rejected")
    rows = await get_decisions(session, project.id, limit=3)
    assert len(rows) == 3


async def test_build_llm_context_with_no_memory_returns_empty(session: AsyncSession, project: Project):
    ctx = await build_llm_context(session, project.id)
    assert ctx == ""


async def test_build_llm_context_includes_memory_and_decisions(
    session: AsyncSession, project: Project
):
    await upsert_memory(session, project.id, content="## Brand & Voice\n- casual\n")
    await append_decision(
        session, project.id, topic="Some topic", decision="rejected", reason="off-brand"
    )
    ctx = await build_llm_context(session, project.id)
    assert "casual" in ctx
    assert "Some topic" in ctx
    assert "off-brand" in ctx
    assert "Decisions Log" in ctx
```

- [ ] **Step 2: Run to confirm tests fail**

```bash
uv run pytest tests/unit/test_memory_service.py -v
```

Expected: `ImportError` — module does not exist yet.

- [ ] **Step 3: Implement memory_service.py**

Create `apps/shared/db/memory_service.py`:

```python
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from apps.shared.db.models import DecisionLog, ProjectMemory


async def get_memory(session: AsyncSession, project_id: UUID) -> ProjectMemory | None:
    return (
        await session.execute(
            select(ProjectMemory).where(ProjectMemory.project_id == project_id)
        )
    ).scalar_one_or_none()


async def upsert_memory(session: AsyncSession, project_id: UUID, *, content: str) -> None:
    stmt = (
        pg_insert(ProjectMemory)
        .values(project_id=project_id, content=content, updated_at=datetime.now(UTC))
        .on_conflict_do_update(
            index_elements=["project_id"],
            set_={"content": content, "updated_at": datetime.now(UTC)},
        )
    )
    await session.execute(stmt)
    await session.flush()


async def append_decision(
    session: AsyncSession,
    project_id: UUID,
    *,
    topic: str,
    decision: str,
    reason: str | None = None,
    draft_id: UUID | None = None,
) -> DecisionLog:
    row = DecisionLog(
        project_id=project_id,
        draft_id=draft_id,
        topic=topic,
        decision=decision,
        reason=reason,
    )
    session.add(row)
    await session.flush()
    return row


async def get_decisions(
    session: AsyncSession, project_id: UUID, *, limit: int = 20
) -> list[DecisionLog]:
    result = await session.execute(
        select(DecisionLog)
        .where(DecisionLog.project_id == project_id)
        .order_by(DecisionLog.created_at.desc())
        .limit(limit)
    )
    return list(result.scalars().all())


async def build_llm_context(session: AsyncSession, project_id: UUID) -> str:
    mem = await get_memory(session, project_id)
    if mem is None:
        return ""

    decisions = await get_decisions(session, project_id, limit=20)
    parts = [mem.content.rstrip()]

    if decisions:
        lines = ["\n## Decisions Log (recent)"]
        for d in reversed(decisions):
            ts = d.created_at.strftime("%Y-%m-%d") if d.created_at else "?"
            reason_part = f": {d.reason}" if d.reason else ""
            lines.append(f"- {ts} {d.decision.upper()} [{d.topic}]{reason_part}")
        parts.append("\n".join(lines))

    return "\n\n".join(parts)
```

- [ ] **Step 4: Run tests to confirm they pass**

```bash
uv run pytest tests/unit/test_memory_service.py -v
```

Expected: all 7 tests pass.

- [ ] **Step 5: Commit**

```bash
git add apps/shared/db/memory_service.py tests/unit/test_memory_service.py
git commit -m "feat: add memory_service — DB-backed project memory and decision log"
```

---

## Task 4: Update `load_context_node`

**Files:**
- Modify: `apps/worker/nodes/load_context.py`
- Rewrite: `tests/unit/test_load_context_node.py`
- Modify: `tests/conftest.py` — add `memory_service` to `_FACTORY_TARGETS` if needed (it uses `session` directly, not `_get_factory`)

`load_context_node` currently reads a file. It needs to call `build_llm_context` from the DB. It receives `project_id` in state so no slug→ID lookup is needed.

- [ ] **Step 1: Rewrite the test**

Replace `tests/unit/test_load_context_node.py` entirely:

```python
from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from apps.shared.db.memory_service import upsert_memory, append_decision
from apps.shared.db.models import Project, User
from apps.worker.nodes.load_context import load_context_node
from apps.worker.state import MarketerState


@pytest.fixture
async def project(session: AsyncSession) -> Project:
    u = User(email=f"lc-{uuid4().hex[:6]}@test.com", hashed_password="x")
    session.add(u)
    await session.flush()
    p = Project(
        slug=f"lc-{uuid4().hex[:6]}",
        display_name="Test",
        status="active",
        channels_active=["x"],
        owner_id=u.id,
    )
    session.add(p)
    await session.flush()
    return p


async def test_load_context_returns_memory_content(session: AsyncSession, project: Project):
    await upsert_memory(session, project.id, content="## Brand & Voice\n- Tone: casual\n")
    state: MarketerState = {
        "project_id": project.id,
        "project_slug": project.slug,
        "run_id": uuid4(),
    }
    out = await load_context_node(state, db_session=session)
    assert "Tone: casual" in out["memory_full"]


async def test_load_context_includes_decisions(session: AsyncSession, project: Project):
    await upsert_memory(session, project.id, content="## Brand & Voice\n- casual\n")
    await append_decision(
        session, project.id, topic="Old topic", decision="rejected", reason="too formal"
    )
    state: MarketerState = {
        "project_id": project.id,
        "project_slug": project.slug,
        "run_id": uuid4(),
    }
    out = await load_context_node(state, db_session=session)
    assert "Old topic" in out["memory_full"]
    assert "too formal" in out["memory_full"]


async def test_load_context_returns_empty_string_when_no_memory(
    session: AsyncSession, project: Project
):
    state: MarketerState = {
        "project_id": project.id,
        "project_slug": project.slug,
        "run_id": uuid4(),
    }
    out = await load_context_node(state, db_session=session)
    assert out["memory_full"] == ""
```

- [ ] **Step 2: Run to confirm tests fail**

```bash
uv run pytest tests/unit/test_load_context_node.py -v
```

Expected: FAIL — `load_context_node` has no `db_session` parameter yet.

- [ ] **Step 3: Rewrite load_context_node**

Replace `apps/worker/nodes/load_context.py` entirely:

```python
from sqlalchemy.ext.asyncio import AsyncSession

from apps.shared.db.memory_service import build_llm_context
from apps.shared.db.session import _get_factory
from apps.worker.state import MarketerState


async def load_context_node(
    state: MarketerState,
    *,
    db_session: AsyncSession | None = None,
) -> dict:
    if db_session is not None:
        memory_full = await build_llm_context(db_session, state["project_id"])
    else:
        async with _get_factory()() as s:
            memory_full = await build_llm_context(s, state["project_id"])
    return {"memory_full": memory_full}
```

- [ ] **Step 4: Run tests**

```bash
uv run pytest tests/unit/test_load_context_node.py -v
```

Expected: all 3 tests pass.

- [ ] **Step 5: Commit**

```bash
git add apps/worker/nodes/load_context.py tests/unit/test_load_context_node.py
git commit -m "feat: load_context_node reads memory from PostgreSQL"
```

---

## Task 5: Update the Memory API Endpoint

**Files:**
- Modify: `apps/dashboard/api/memory.py`
- Rewrite: `tests/integration/test_memory_endpoint.py`

The API contract stays identical: `GET` returns `{ content, updated_at }`, `PUT` accepts `{ content }`. Only the storage backend changes.

- [ ] **Step 1: Rewrite the integration test**

Replace `tests/integration/test_memory_endpoint.py` entirely:

```python
from uuid import UUID, uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from apps.shared.db.models import Project, User


@pytest.fixture
async def mem_project(session: AsyncSession, authed_client) -> tuple:
    me = (await authed_client.get("/api/auth/me")).json()
    user_id = UUID(me["id"])
    slug = f"mem-{uuid4().hex[:6]}"
    p = Project(
        slug=slug,
        display_name="Mem",
        status="active",
        channels_active=["x"],
        owner_id=user_id,
    )
    session.add(p)
    await session.flush()
    return authed_client, slug, p.id


async def test_get_memory_returns_empty_string_when_no_row(mem_project):
    client, slug, _ = mem_project
    r = await client.get(f"/api/projects/{slug}/memory")
    assert r.status_code == 200
    assert r.json()["content"] == ""
    assert r.json()["updated_at"] is None


async def test_put_memory_creates_row(mem_project):
    client, slug, _ = mem_project
    r = await client.put(
        f"/api/projects/{slug}/memory",
        json={"content": "## Brand & Voice\n- formal\n"},
    )
    assert r.status_code == 200
    assert r.json()["ok"] is True


async def test_put_then_get_roundtrip(mem_project):
    client, slug, _ = mem_project
    content = "## Brand & Voice\n- Tone: casual\n"
    await client.put(f"/api/projects/{slug}/memory", json={"content": content})
    r = await client.get(f"/api/projects/{slug}/memory")
    assert r.status_code == 200
    assert r.json()["content"] == content
    assert r.json()["updated_at"] is not None


async def test_get_memory_404_for_unknown_project(authed_client):
    r = await authed_client.get("/api/projects/nonexistent-slug/memory")
    assert r.status_code == 404
```

- [ ] **Step 2: Run to confirm tests fail**

```bash
uv run pytest tests/integration/test_memory_endpoint.py -v
```

Expected: FAIL — current implementation reads from filesystem.

- [ ] **Step 3: Rewrite memory.py**

Replace `apps/dashboard/api/memory.py` entirely:

```python
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.dashboard.api.auth import require_user
from apps.shared.db.memory_service import get_memory, upsert_memory
from apps.shared.db.models import Project, User
from apps.shared.db.session import _get_factory

router = APIRouter(prefix="/api/projects", dependencies=[Depends(require_user)])


class SaveMemoryBody(BaseModel):
    content: str


async def _get_project_id(session: AsyncSession, slug: str, user_id: UUID) -> UUID:
    proj = (
        await session.execute(
            select(Project).where(Project.slug == slug, Project.owner_id == user_id)
        )
    ).scalar_one_or_none()
    if proj is None:
        raise HTTPException(404, f"project {slug!r} not found")
    return proj.id


@router.get("/{slug}/memory")
async def get_memory_endpoint(slug: str, user: User = Depends(require_user)) -> dict:
    async with _get_factory()() as session:
        project_id = await _get_project_id(session, slug, user.id)
        row = await get_memory(session, project_id)
    if row is None:
        return {"content": "", "updated_at": None}
    return {
        "content": row.content,
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
    }


@router.put("/{slug}/memory")
async def save_memory_endpoint(
    slug: str, body: SaveMemoryBody, user: User = Depends(require_user)
) -> dict:
    async with _get_factory()() as session:
        project_id = await _get_project_id(session, slug, user.id)
        await upsert_memory(session, project_id, content=body.content)
        await session.commit()
    return {"ok": True}
```

- [ ] **Step 4: Run tests**

```bash
uv run pytest tests/integration/test_memory_endpoint.py -v
```

Expected: all 4 tests pass.

- [ ] **Step 5: Commit**

```bash
git add apps/dashboard/api/memory.py tests/integration/test_memory_endpoint.py
git commit -m "feat: memory API reads and writes from PostgreSQL"
```

---

## Task 6: Update Reject Endpoint to Write DecisionLog

**Files:**
- Modify: `apps/dashboard/api/drafts.py`
- Modify: `tests/integration/test_approve_reject_endpoints.py`

Currently `reject_draft` writes a line to the markdown file via `MemoryStore`. Replace with `append_decision`.

- [ ] **Step 1: Update the reject test**

In `tests/integration/test_approve_reject_endpoints.py`, replace the `test_reject_writes_decisions_log` test. Also remove the `monkeypatch`/`tmp_path` setup from the `pending_draft` fixture — they're no longer needed:

```python
# Replace the entire pending_draft fixture with this cleaner version:
@pytest.fixture
async def pending_draft(session, authed_client):
    me = (await authed_client.get("/api/auth/me")).json()
    user_id = UUID(me["id"])
    slug = f"kbtu-{uuid4().hex[:4]}"
    p = Project(
        slug=slug, display_name="K", status="active", channels_active=["x"], owner_id=user_id
    )
    session.add(p)
    await session.flush()
    r = AgentRun(
        project_id=p.id,
        agent_type="marketer",
        trigger="cron",
        status="success",
        started_at=datetime.now(UTC),
    )
    session.add(r)
    await session.flush()
    d = Draft(
        project_id=p.id,
        run_id=r.id,
        channel="x",
        status="pending",
        topic="Test topic",
        content={"body": "hello"},
    )
    session.add(d)
    await session.flush()
    return d, p


# Replace test_reject_writes_decisions_log with:
async def test_reject_writes_decision_log_row(authed_client, pending_draft, session):
    from sqlalchemy import select
    from apps.shared.db.models import DecisionLog

    draft, project = pending_draft
    r = await authed_client.post(
        f"/api/projects/{project.slug}/drafts/{draft.id}/reject",
        json={"reason": "too formal"},
    )
    assert r.status_code == 200
    rows = (
        await session.execute(
            select(DecisionLog).where(DecisionLog.project_id == project.id)
        )
    ).scalars().all()
    assert len(rows) == 1
    assert rows[0].decision == "rejected"
    assert rows[0].reason == "too formal"
    assert rows[0].topic == "Test topic"
```

- [ ] **Step 2: Run to confirm new test fails**

```bash
uv run pytest tests/integration/test_approve_reject_endpoints.py::test_reject_writes_decision_log_row -v
```

Expected: FAIL — no DecisionLog row created yet.

- [ ] **Step 3: Update drafts.py reject endpoint**

In `apps/dashboard/api/drafts.py`, replace the entire `reject_draft` function and remove the `MemoryStore` import:

```python
# Remove these two imports at the top:
# from apps.shared.config import get_settings
# from apps.worker.mcp_client import MemoryStore, list_pending

# Add this import instead:
from apps.shared.db.memory_service import append_decision

# Replace the reject_draft function:
@router.post("/drafts/{draft_id}/reject")
async def reject_draft(
    slug: str, draft_id: UUID, body: RejectBody, user: User = Depends(require_user)
) -> dict:
    async with _get_factory()() as session:
        proj = await _get_project(session, slug, user.id)
        await reject_db(session, draft_id, reason=body.reason)
        d = await session.get(Draft, draft_id)
        topic = d.topic if d else "(unknown)"
        await append_decision(
            session,
            proj.id,
            draft_id=draft_id,
            topic=topic,
            decision="rejected",
            reason=body.reason,
        )
        await session.commit()
    return {"ok": True, "draft_id": str(draft_id)}
```

The full updated `apps/dashboard/api/drafts.py` imports section becomes:

```python
from datetime import date  # remove this — no longer needed
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.dashboard.api.auth import require_user
from apps.shared.db.memory_service import append_decision
from apps.shared.db.models import Draft, Project, User
from apps.shared.db.session import _get_factory
from apps.worker.graphs.publish import publish_approved_draft
from apps.worker.mcp_client import list_pending
from apps.worker.mcp_client import approve as approve_db
from apps.worker.mcp_client import reject as reject_db
```

- [ ] **Step 4: Run all reject/approve tests**

```bash
uv run pytest tests/integration/test_approve_reject_endpoints.py -v
```

Expected: all tests pass.

- [ ] **Step 5: Commit**

```bash
git add apps/dashboard/api/drafts.py tests/integration/test_approve_reject_endpoints.py
git commit -m "feat: reject endpoint writes DecisionLog row instead of markdown file"
```

---

## Task 7: Remove MemoryStore from research_node and mcp_client

**Files:**
- Modify: `apps/worker/nodes/research.py`
- Modify: `apps/worker/mcp_client.py`

Research tracking is already handled by `ResearchSeen`. Remove the `MemoryStore.append_section` call in `research_node`.

- [ ] **Step 1: Update research_node**

In `apps/worker/nodes/research.py`, remove the MemoryStore import and the `append_section` block:

```python
import os

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from sqlalchemy.ext.asyncio import AsyncSession
from tavily import AsyncTavilyClient

from apps.shared.config import get_settings
from apps.shared.db.session import _get_factory
from apps.worker.mcp_client import SearchService
from apps.worker.state import MarketerState

_QUERY_SYSTEM = """You are a research assistant for a content marketer.
Given the project memory and any CEO inputs, generate ONE concise search query (max 10 words) to find fresh, relevant content ideas for today's post.
Output only the query string. No explanation, no quotes."""


async def _derive_query(memory_full: str, ceo_inputs: list[str]) -> str:
    llm = ChatOpenAI(model="gpt-4o-mini", api_key=os.getenv("OPENAI_API_KEY"), temperature=0.3)
    human_content = f"## Project Memory\n{memory_full}"
    if ceo_inputs:
        human_content += f"\n\n## Latest CEO Input\n{ceo_inputs[-1]}"
    resp = await llm.ainvoke([
        SystemMessage(content=_QUERY_SYSTEM),
        HumanMessage(content=human_content),
    ])
    return resp.content.strip().strip('"').strip("'")


async def research_node(
    state: MarketerState,
    *,
    db_session: AsyncSession | None = None,
) -> dict:
    query = await _derive_query(state.get("memory_full", ""), state.get("ceo_inputs", []))
    api_key = get_settings().tavily_api_key or os.getenv("TAVILI_API_KEY")
    svc = SearchService(client=AsyncTavilyClient(api_key=api_key))

    if db_session is not None:
        results = await svc.search_dedup(db_session, project_id=state["project_id"], query=query)
    else:
        async with _get_factory()() as s:
            results = await svc.search_dedup(s, project_id=state["project_id"], query=query)

    return {"research": results}
```

- [ ] **Step 2: Update mcp_client.py**

Remove `MemoryStore` from `apps/worker/mcp_client.py`:

```python
"""Plan 1: in-process re-exports of MCP server pure-Python entry points.

In Plan 6 we may swap to a remote FastMCP client. This module is the
single import surface so individual nodes don't depend on package paths.
"""
from apps.mcp_servers.queue_postgres.server import (
    enqueue_draft,
    list_pending,
    approve,
    reject,
    mark_published,
)
from apps.mcp_servers.search_tavily.server import SearchService
from apps.mcp_servers.shortener_utm.server import create_short, get_clicks
from apps.mcp_servers.publisher_x.server import PublishError, XPublisher

__all__ = [
    "PublishError",
    "SearchService",
    "XPublisher",
    "approve",
    "create_short",
    "enqueue_draft",
    "get_clicks",
    "list_pending",
    "mark_published",
    "reject",
]
```

- [ ] **Step 3: Run full unit test suite**

```bash
uv run pytest tests/unit -v
```

Expected: all tests pass (the old `test_memory_markdown.py` tests will now fail — delete that file).

- [ ] **Step 4: Delete the old markdown memory test file**

```bash
git rm tests/unit/test_memory_markdown.py
```

- [ ] **Step 5: Run tests again**

```bash
uv run pytest tests/unit -v
```

Expected: all remaining unit tests pass.

- [ ] **Step 6: Commit**

```bash
git add apps/worker/nodes/research.py apps/worker/mcp_client.py
git commit -m "refactor: remove MemoryStore from research_node and mcp_client"
```

---

## Task 8: Replace memory_markdown MCP Server with Postgres-Backed Version

**Files:**
- Modify: `apps/mcp_servers/memory_markdown/server.py`

The conversational agent (`marketer_agent.py`) uses this as an MCP stdio server. Replace the filesystem `MemoryStore` with DB calls so the agent can read/write project memory without touching the filesystem.

- [ ] **Step 1: Rewrite the server**

Replace `apps/mcp_servers/memory_markdown/server.py` entirely:

```python
"""Memory MCP server — PostgreSQL backed.

Tools:
  get_memory(project_slug)          → str  (full memory content)
  save_memory(project_slug, content) → {"ok": True}
  get_decisions(project_slug, limit) → list[dict]
  append_decision(project_slug, topic, decision, reason) → {"ok": True}
"""
import asyncio
from uuid import UUID

from fastmcp import FastMCP
from sqlalchemy import select

from apps.shared.db.memory_service import (
    append_decision as db_append_decision,
    get_decisions as db_get_decisions,
    get_memory as db_get_memory,
    upsert_memory,
)
from apps.shared.db.models import Project
from apps.shared.db.session import _get_factory

mcp = FastMCP("memory-postgres")


def _run(coro):
    return asyncio.get_event_loop().run_until_complete(coro)


async def _resolve_project_id(slug: str) -> UUID:
    async with _get_factory()() as session:
        proj = (
            await session.execute(select(Project).where(Project.slug == slug))
        ).scalar_one_or_none()
    if proj is None:
        raise ValueError(f"Project {slug!r} not found")
    return proj.id


@mcp.tool
def get_memory(project_slug: str) -> str:
    """Return the full memory content for a project."""
    async def _inner():
        async with _get_factory()() as session:
            pid = (
                await session.execute(select(Project.id).where(Project.slug == project_slug))
            ).scalar_one_or_none()
            if pid is None:
                return ""
            row = await db_get_memory(session, pid)
            return row.content if row else ""
    return _run(_inner())


@mcp.tool
def save_memory(project_slug: str, content: str) -> dict:
    """Replace the full memory content for a project."""
    async def _inner():
        async with _get_factory()() as session:
            pid = (
                await session.execute(select(Project.id).where(Project.slug == project_slug))
            ).scalar_one_or_none()
            if pid is None:
                raise ValueError(f"Project {project_slug!r} not found")
            await upsert_memory(session, pid, content=content)
            await session.commit()
    _run(_inner())
    return {"ok": True}


@mcp.tool
def get_decisions(project_slug: str, limit: int = 20) -> list[dict]:
    """Return recent decisions for a project."""
    async def _inner():
        async with _get_factory()() as session:
            pid = (
                await session.execute(select(Project.id).where(Project.slug == project_slug))
            ).scalar_one_or_none()
            if pid is None:
                return []
            rows = await db_get_decisions(session, pid, limit=limit)
            return [
                {
                    "topic": r.topic,
                    "decision": r.decision,
                    "reason": r.reason,
                    "created_at": r.created_at.isoformat() if r.created_at else None,
                }
                for r in rows
            ]
    return _run(_inner())


@mcp.tool
def append_decision(
    project_slug: str, topic: str, decision: str, reason: str = ""
) -> dict:
    """Record an approve or reject decision."""
    async def _inner():
        async with _get_factory()() as session:
            pid = (
                await session.execute(select(Project.id).where(Project.slug == project_slug))
            ).scalar_one_or_none()
            if pid is None:
                raise ValueError(f"Project {project_slug!r} not found")
            await db_append_decision(
                session, pid, topic=topic, decision=decision, reason=reason or None
            )
            await session.commit()
    _run(_inner())
    return {"ok": True}


if __name__ == "__main__":
    mcp.run()
```

- [ ] **Step 2: Run full test suite**

```bash
uv run pytest tests/ -v --ignore=tests/integration/test_marketer_graph_full_run.py -q
```

Expected: all tests pass.

- [ ] **Step 3: Commit**

```bash
git add apps/mcp_servers/memory_markdown/server.py
git commit -m "feat: memory MCP server backed by PostgreSQL instead of filesystem"
```

---

## Task 9: Data Migration Script

**Files:**
- Create: `scripts/migrate_markdown_to_postgres.py`

One-time script to seed existing `data/projects/<slug>/marketer.md` files into the new DB tables.

- [ ] **Step 1: Write the migration script**

Create `scripts/migrate_markdown_to_postgres.py`:

```python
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
```

- [ ] **Step 2: Run the migration**

```bash
uv run python -m scripts.migrate_markdown_to_postgres
```

Expected output (example):
```
  OK   kbtu-bot — memory upserted (542 chars)
Migration complete.
```

- [ ] **Step 3: Commit**

```bash
git add scripts/migrate_markdown_to_postgres.py
git commit -m "chore: one-time migration script for markdown → postgres memory"
```

---

## Task 10: Full Test Suite Verification

- [ ] **Step 1: Run all tests**

```bash
uv run pytest tests/ -q
```

Expected: all tests pass, no files touch `data/projects/`.

- [ ] **Step 2: Run linter**

```bash
uv run ruff check . && uv run ruff format --check .
```

Expected: no errors.

- [ ] **Step 3: Final commit if any lint fixes were needed**

```bash
git add -p
git commit -m "chore: lint fixes after memory postgres refactor"
```

---

## Self-Review

**Spec coverage check:**

| Requirement | Task |
|---|---|
| Remove filesystem markdown for memory | Tasks 4, 5, 7 |
| ProjectMemory table in Postgres | Tasks 1, 2, 3 |
| DecisionLog table (reject writes row) | Tasks 1, 2, 6 |
| load_context_node uses DB | Task 4 |
| Memory API unchanged contract | Task 5 |
| Frontend: zero changes needed | ✓ API contract preserved |
| MCP server works with DB | Task 8 |
| Existing data migrated | Task 9 |
| All tests updated | Tasks 3, 4, 5, 6, 7 |
| conftest.py `_FACTORY_TARGETS` | memory_service uses session directly — no patch needed |

**Type consistency check:**
- `build_llm_context(session, project_id)` defined in Task 3, used in Task 4 ✓
- `append_decision(session, project_id, *, topic, decision, reason, draft_id)` defined in Task 3, used in Tasks 6, 9 ✓
- `upsert_memory(session, project_id, *, content)` defined in Task 3, used in Tasks 5, 8, 9 ✓
- `get_memory(session, project_id)` defined in Task 3, used in Tasks 5, 8 ✓

**Placeholder scan:** None found.
