# MVP Vertical Slice Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ship an end-to-end working slice of the Solo-Business agent platform — cron-tick → web research → generate X (Twitter) draft → enqueue → CEO approves in web dashboard → auto-publish to X → UTM clicks logged. One hardcoded project, no Telegram bot, no onboarding wizard, no LinkedIn or Email channels yet.

**Architecture:** MCP-first. Five FastMCP servers expose tools (queue, memory, search, shortener, X publisher). One LangGraph worker runs the marketer graph on a cron. One FastAPI+Next.js dashboard exposes approval UX. Postgres holds runtime state, markdown files on local volume hold long-term agent memory. All deployable to Railway, but Plan 1 targets local dev correctness first.

**Tech Stack:** Python 3.13, LangGraph, FastMCP, FastAPI, Next.js 15 (shadcn/ui + Tailwind), Postgres 16 + Alembic, SQLAlchemy 2.0, Pydantic v2, Tweepy (X API), pytest, Playwright (e2e).

**Out of scope for Plan 1 (deferred to later plans):**
- Telegram bot
- LinkedIn and Email channels
- Onboarding wizard / multi-tenant UI
- Memory editor in dashboard
- Analytics page
- Daily digest & alerts
- Nightly git backup of memory
- Magic-link email auth (use simple shared-secret bearer token for Plan 1)

---

## File Structure

```
Solo-Business/
├── pyproject.toml                       # uv-managed, Python 3.13
├── .env.example                         # template, never committed real creds
├── .gitignore
├── docker-compose.yml                   # local Postgres
├── alembic.ini
├── alembic/
│   ├── env.py
│   └── versions/
│       └── 0001_initial.py
├── shared/
│   ├── __init__.py
│   ├── config.py                        # Settings via pydantic-settings
│   ├── db/
│   │   ├── __init__.py
│   │   ├── models.py                    # SQLAlchemy ORM
│   │   └── session.py                   # async session factory
│   └── schemas/
│       ├── __init__.py
│       └── drafts.py                    # Pydantic v2 schemas (X content shape)
├── mcp_servers/
│   ├── __init__.py
│   ├── queue_postgres/
│   │   ├── __init__.py
│   │   └── server.py                    # FastMCP: enqueue/list/approve/reject/mark_published
│   ├── memory_markdown/
│   │   ├── __init__.py
│   │   └── server.py                    # FastMCP: read/write/append H2 sections
│   ├── search_tavily/
│   │   ├── __init__.py
│   │   └── server.py                    # FastMCP: search + extract w/ dedup
│   ├── shortener_utm/
│   │   ├── __init__.py
│   │   └── server.py                    # FastMCP: create_short, get_clicks
│   └── publisher_x/
│       ├── __init__.py
│       └── server.py                    # FastMCP: post_tweet via Tweepy
├── apps/
│   ├── __init__.py
│   ├── worker/
│   │   ├── __init__.py
│   │   ├── main.py                      # APScheduler entrypoint
│   │   ├── mcp_client.py                # one wrapper around all MCP servers
│   │   ├── graphs/
│   │   │   ├── __init__.py
│   │   │   ├── marketer.py              # main cron graph
│   │   │   └── publish.py               # publish sub-graph (post-approve)
│   │   └── nodes/
│   │       ├── __init__.py
│   │       ├── load_context.py
│   │       ├── research.py
│   │       ├── strategize.py
│   │       ├── draft_x.py
│   │       ├── enqueue.py
│   │       └── publish_x.py
│   └── dashboard/
│       ├── api/
│       │   ├── __init__.py
│       │   ├── main.py                  # FastAPI app
│       │   ├── auth.py                  # bearer token middleware
│       │   ├── drafts.py                # /api/projects/<slug>/drafts endpoints
│       │   └── shortener.py             # /r/<code> redirect handler
│       └── web/
│           ├── package.json
│           ├── next.config.js
│           ├── tsconfig.json
│           ├── tailwind.config.ts
│           ├── components.json           # shadcn config
│           └── app/
│               ├── layout.tsx
│               ├── login/page.tsx
│               ├── projects/page.tsx
│               └── projects/[slug]/queue/page.tsx
├── data/                                # gitignored, holds projects/<slug>/marketer.md locally
│   └── .gitkeep
├── scripts/
│   ├── bootstrap_kbtu_project.py        # creates DB row + writes marketer.md
│   └── e2e_smoke.py                     # full pipeline run, used in CI
└── tests/
    ├── conftest.py                      # postgres fixture, tmp_path overrides
    ├── unit/
    │   ├── test_memory_markdown.py
    │   ├── test_queue_postgres.py
    │   ├── test_shortener_utm.py
    │   ├── test_load_context_node.py
    │   ├── test_strategize_node.py
    │   └── test_draft_x_node.py
    ├── integration/
    │   ├── test_marketer_graph_full_run.py
    │   └── test_approve_publish_flow.py
    └── e2e/
        └── test_dashboard_queue.spec.ts # Playwright
```

---

## Task 1: Project scaffolding and tooling

**Files:**
- Create: `pyproject.toml`
- Create: `.env.example`
- Create: `.gitignore`
- Create: `docker-compose.yml`
- Modify: existing `main.py` → delete (replaced by app entrypoints)

- [ ] **Step 1: Replace `pyproject.toml` with full dependency list**

```toml
[project]
name = "solo-business"
version = "0.1.0"
requires-python = ">=3.13"
dependencies = [
  "langchain>=1.2.15",
  "langchain-anthropic>=1.4.1",
  "langchain-openai>=1.1.13",
  "langgraph>=1.1.6",
  "langchain-core>=1.3.0",
  "fastmcp>=2.0.0",
  "fastapi>=0.115.0",
  "uvicorn[standard]>=0.32.0",
  "sqlalchemy[asyncio]>=2.0.36",
  "asyncpg>=0.30.0",
  "alembic>=1.14.0",
  "pydantic>=2.10.0",
  "pydantic-settings>=2.7.0",
  "apscheduler>=3.10.4",
  "tweepy>=4.14.0",
  "tavily-python>=0.5.0",
  "httpx>=0.28.0",
  "python-multipart>=0.0.20",
  "tenacity>=9.0.0",
  "structlog>=24.4.0",
]

[dependency-groups]
dev = [
  "pytest>=8.3.0",
  "pytest-asyncio>=0.24.0",
  "pytest-mock>=3.14.0",
  "ruff>=0.8.0",
  "mypy>=1.13.0",
]

[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]

[tool.ruff]
line-length = 100
target-version = "py313"

[tool.ruff.lint]
select = ["E", "F", "I", "B", "UP", "N", "RUF"]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["shared", "mcp_servers", "apps"]
```

- [ ] **Step 2: Write `.env.example`**

```bash
# Postgres (local docker-compose default)
DATABASE_URL=postgresql+asyncpg://solo:solo@localhost:5432/solo_business

# LLM
ANTHROPIC_API_KEY=sk-ant-...

# Search
TAVILY_API_KEY=tvly-...

# X / Twitter (OAuth 1.0a user context for own account)
X_API_KEY=
X_API_SECRET=
X_ACCESS_TOKEN=
X_ACCESS_TOKEN_SECRET=

# Dashboard auth (Plan 1: shared bearer token; Plan 4 will swap to magic link)
DASHBOARD_AUTH_TOKEN=change-me-to-a-long-random-string

# Active project for Plan 1 (single-tenant)
ACTIVE_PROJECT_SLUG=kbtu-bot

# Where markdown memory lives
DATA_DIR=./data

# Public base URL for shortener (during local dev: http://localhost:8000)
SHORTENER_BASE_URL=http://localhost:8000

# Cron schedule (cron expression in worker tz). Default: Mon/Wed/Fri 10:00.
MARKETER_CRON=0 10 * * 1,3,5
```

- [ ] **Step 3: Write `.gitignore`**

```gitignore
# Python
__pycache__/
*.py[cod]
.venv/
*.egg-info/
.pytest_cache/
.mypy_cache/
.ruff_cache/

# Env
.env
.env.local

# Data (markdown memory lives here in dev)
data/projects/

# Node
node_modules/
.next/
out/

# OS
.DS_Store
```

- [ ] **Step 4: Write `docker-compose.yml`**

```yaml
services:
  postgres:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: solo
      POSTGRES_PASSWORD: solo
      POSTGRES_DB: solo_business
    ports:
      - "5432:5432"
    volumes:
      - postgres_data:/var/lib/postgresql/data

volumes:
  postgres_data:
```

- [ ] **Step 5: Delete placeholder `main.py`**

```bash
rm main.py
```

- [ ] **Step 6: Install deps and verify lockfile**

Run: `uv sync`
Expected: creates `.venv/`, writes `uv.lock`. No errors.

- [ ] **Step 7: Commit**

```bash
git add pyproject.toml .env.example .gitignore docker-compose.yml uv.lock
git rm --cached main.py 2>/dev/null || true
git rm main.py
git commit -m "chore: project scaffolding for Plan 1 MVP"
```

---

## Task 2: Postgres + Alembic baseline

**Files:**
- Create: `alembic.ini`
- Create: `alembic/env.py`
- Create: `alembic/script.py.mako`
- Create: `alembic/versions/0001_initial.py`
- Create: `shared/__init__.py`
- Create: `shared/config.py`

- [ ] **Step 1: Start Postgres locally**

Run: `docker compose up -d postgres`
Expected: container `postgres` running, port 5432 reachable.

- [ ] **Step 2: Initialize Alembic**

Run: `uv run alembic init -t async alembic`
Expected: creates `alembic/` directory and `alembic.ini`.

- [ ] **Step 3: Write `shared/config.py`**

```python
from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    anthropic_api_key: str = ""
    tavily_api_key: str = ""

    x_api_key: str = ""
    x_api_secret: str = ""
    x_access_token: str = ""
    x_access_token_secret: str = ""

    dashboard_auth_token: str
    active_project_slug: str = "kbtu-bot"
    data_dir: Path = Field(default=Path("./data"))
    shortener_base_url: str = "http://localhost:8000"
    marketer_cron: str = "0 10 * * 1,3,5"


@lru_cache
def get_settings() -> Settings:
    return Settings()
```

- [ ] **Step 4: Write `shared/__init__.py`** (empty stub)

```python
```

- [ ] **Step 5: Wire Alembic to use `Settings.database_url`**

Edit `alembic/env.py`. Replace the section that reads the URL from `alembic.ini` with:

```python
import asyncio
from logging.config import fileConfig

from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config

from alembic import context
from shared.config import get_settings

config = context.config
config.set_main_option("sqlalchemy.url", get_settings().database_url)

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# We attach metadata in Task 3 once models exist
target_metadata = None


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(url=url, target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await connectable.dispose()


def run_migrations_online() -> None:
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
```

- [ ] **Step 6: Verify Alembic boots without error**

Run: `uv run alembic current`
Expected: prints empty current revision, no traceback.

- [ ] **Step 7: Commit**

```bash
git add alembic.ini alembic/ shared/
git commit -m "feat: alembic baseline with async config wired to settings"
```

---

## Task 3: SQLAlchemy models for all Plan 1 tables

**Files:**
- Create: `shared/db/__init__.py`
- Create: `shared/db/models.py`
- Create: `shared/db/session.py`
- Modify: `alembic/env.py` (set `target_metadata`)
- Test: `tests/conftest.py`, `tests/unit/test_models_smoke.py`

- [ ] **Step 1: Write `shared/db/__init__.py`**

```python
from shared.db.models import (
    AgentRun,
    Click,
    CeoInput,
    Draft,
    Project,
    ResearchSeen,
    UtmLink,
    Base,
)
from shared.db.session import get_session, get_engine

__all__ = [
    "AgentRun",
    "Base",
    "CeoInput",
    "Click",
    "Draft",
    "Project",
    "ResearchSeen",
    "UtmLink",
    "get_engine",
    "get_session",
]
```

- [ ] **Step 2: Write `shared/db/session.py`**

```python
from collections.abc import AsyncIterator
from functools import lru_cache

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine

from shared.config import get_settings


@lru_cache
def get_engine() -> AsyncEngine:
    return create_async_engine(get_settings().database_url, echo=False)


_session_factory: async_sessionmaker[AsyncSession] | None = None


def _get_factory() -> async_sessionmaker[AsyncSession]:
    global _session_factory
    if _session_factory is None:
        _session_factory = async_sessionmaker(get_engine(), expire_on_commit=False)
    return _session_factory


async def get_session() -> AsyncIterator[AsyncSession]:
    async with _get_factory()() as session:
        yield session
```

- [ ] **Step 3: Write `shared/db/models.py`**

```python
from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import ARRAY, ForeignKey, Numeric, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    slug: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(128), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="active")
    channels_active: Mapped[list[str]] = mapped_column(ARRAY(String), nullable=False)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class AgentRun(Base):
    __tablename__ = "agent_runs"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(ForeignKey("projects.id"), nullable=False)
    agent_type: Mapped[str] = mapped_column(String(32), nullable=False)
    trigger: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    started_at: Mapped[datetime] = mapped_column(nullable=False)
    finished_at: Mapped[datetime | None]
    error: Mapped[str | None] = mapped_column(Text)
    cost_usd: Mapped[Decimal | None] = mapped_column(Numeric(10, 4))
    langgraph_thread_id: Mapped[str | None] = mapped_column(String(64))


class UtmLink(Base):
    __tablename__ = "utm_links"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(ForeignKey("projects.id"), nullable=False)
    draft_id: Mapped[UUID | None] = mapped_column(ForeignKey("drafts.id"))
    short_code: Mapped[str] = mapped_column(String(16), unique=True, nullable=False)
    target_url: Mapped[str] = mapped_column(Text, nullable=False)
    utm_source: Mapped[str | None] = mapped_column(String(32))
    utm_medium: Mapped[str | None] = mapped_column(String(32))
    utm_campaign: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    clicks: Mapped[list["Click"]] = relationship(back_populates="utm_link")


class Click(Base):
    __tablename__ = "clicks"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    utm_link_id: Mapped[UUID] = mapped_column(ForeignKey("utm_links.id"), nullable=False)
    ts: Mapped[datetime] = mapped_column(server_default=func.now())
    ip_hash: Mapped[str | None] = mapped_column(String(64))
    user_agent: Mapped[str | None] = mapped_column(Text)
    referrer: Mapped[str | None] = mapped_column(Text)

    utm_link: Mapped[UtmLink] = relationship(back_populates="clicks")


class Draft(Base):
    __tablename__ = "drafts"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(ForeignKey("projects.id"), nullable=False)
    run_id: Mapped[UUID] = mapped_column(ForeignKey("agent_runs.id"), nullable=False)
    channel: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")
    topic: Mapped[str] = mapped_column(Text, nullable=False)
    content: Mapped[dict] = mapped_column(JSONB, nullable=False)
    hypothesis_tag: Mapped[str | None] = mapped_column(String(64))
    utm_link_id: Mapped[UUID | None] = mapped_column(ForeignKey("utm_links.id"))
    ceo_notes: Mapped[str | None] = mapped_column(Text)
    edited_content: Mapped[dict | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    decided_at: Mapped[datetime | None]
    published_at: Mapped[datetime | None]
    external_id: Mapped[str | None] = mapped_column(String(128))


class CeoInput(Base):
    __tablename__ = "ceo_inputs"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    project_id: Mapped[UUID | None] = mapped_column(ForeignKey("projects.id"))
    source: Mapped[str] = mapped_column(String(32), nullable=False)
    raw_text: Mapped[str | None] = mapped_column(Text)
    attached_url: Mapped[str | None] = mapped_column(Text)
    consumed_in_run: Mapped[UUID | None] = mapped_column(ForeignKey("agent_runs.id"))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class ResearchSeen(Base):
    __tablename__ = "research_seen"
    __table_args__ = (UniqueConstraint("project_id", "url_hash", name="uq_research_project_url"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(ForeignKey("projects.id"), nullable=False)
    url_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    url: Mapped[str] = mapped_column(Text, nullable=False)
    seen_at: Mapped[datetime] = mapped_column(server_default=func.now())
```

- [ ] **Step 4: Wire metadata into `alembic/env.py`**

In `alembic/env.py`, replace `target_metadata = None` with:

```python
from shared.db.models import Base

target_metadata = Base.metadata
```

- [ ] **Step 5: Generate the initial migration**

Run: `uv run alembic revision --autogenerate -m "initial schema"`
Expected: file `alembic/versions/<rev>_initial_schema.py` created with `op.create_table` calls for all 7 tables.

- [ ] **Step 6: Apply migration**

Run: `uv run alembic upgrade head`
Expected: no error; verify with `docker compose exec postgres psql -U solo -d solo_business -c "\dt"` — all 7 tables listed (plus `alembic_version`).

- [ ] **Step 7: Write `tests/conftest.py`**

```python
import asyncio
from collections.abc import AsyncIterator

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from shared.config import get_settings
from shared.db.models import Base


@pytest_asyncio.fixture(scope="session")
async def engine():
    eng = create_async_engine(get_settings().database_url, echo=False)
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield eng
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await eng.dispose()


@pytest_asyncio.fixture
async def session(engine) -> AsyncIterator[AsyncSession]:
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as s:
        yield s
        await s.rollback()
```

- [ ] **Step 8: Write smoke test `tests/unit/test_models_smoke.py`**

```python
from uuid import uuid4

import pytest

from shared.db.models import Project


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
```

- [ ] **Step 9: Run test to verify schema works**

Run: `uv run pytest tests/unit/test_models_smoke.py -v`
Expected: 1 passed.

- [ ] **Step 10: Commit**

```bash
git add shared/db/ alembic/ tests/
git commit -m "feat: SQLAlchemy models + initial migration"
```

---

## Task 4: Pydantic schemas for draft content shapes

**Files:**
- Create: `shared/schemas/__init__.py`
- Create: `shared/schemas/drafts.py`
- Test: `tests/unit/test_draft_schemas.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/unit/test_draft_schemas.py
import pytest
from pydantic import ValidationError

from shared.schemas.drafts import XContent


def test_x_content_rejects_over_280_chars():
    with pytest.raises(ValidationError):
        XContent(body="a" * 281)


def test_x_content_accepts_280():
    c = XContent(body="a" * 280)
    assert len(c.body) == 280


def test_x_content_strips_whitespace():
    c = XContent(body="   hello   ")
    assert c.body == "hello"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/unit/test_draft_schemas.py -v`
Expected: FAIL with `ModuleNotFoundError: shared.schemas.drafts`.

- [ ] **Step 3: Write `shared/schemas/__init__.py`**

```python
from shared.schemas.drafts import XContent

__all__ = ["XContent"]
```

- [ ] **Step 4: Write `shared/schemas/drafts.py`**

```python
from pydantic import BaseModel, Field, field_validator


class XContent(BaseModel):
    body: str = Field(min_length=1, max_length=280)

    @field_validator("body", mode="before")
    @classmethod
    def strip(cls, v: str) -> str:
        return v.strip() if isinstance(v, str) else v
```

- [ ] **Step 5: Run test to verify it passes**

Run: `uv run pytest tests/unit/test_draft_schemas.py -v`
Expected: 3 passed.

- [ ] **Step 6: Commit**

```bash
git add shared/schemas/ tests/unit/test_draft_schemas.py
git commit -m "feat: XContent schema with 280-char validation"
```

---

## Task 5: MCP server — memory-markdown

**Files:**
- Create: `mcp_servers/__init__.py`
- Create: `mcp_servers/memory_markdown/__init__.py`
- Create: `mcp_servers/memory_markdown/server.py`
- Test: `tests/unit/test_memory_markdown.py`

The memory-markdown MCP reads/writes a per-agent-per-project markdown file with H2 sections. Append-only for log sections, idempotent overwrites for state sections, mtime-based conflict detection.

- [ ] **Step 1: Write the failing test**

```python
# tests/unit/test_memory_markdown.py
from pathlib import Path

import pytest

from mcp_servers.memory_markdown.server import (
    MemoryStore,
    SectionNotFoundError,
)


@pytest.fixture
def store(tmp_path: Path) -> MemoryStore:
    return MemoryStore(data_dir=tmp_path)


@pytest.fixture
def sample_md(tmp_path: Path) -> Path:
    p = tmp_path / "projects" / "kbtu" / "marketer.md"
    p.parent.mkdir(parents=True)
    p.write_text(
        "# Marketer Memory: kbtu\n"
        "\n"
        "## Brand & Voice\n"
        "- Tone: casual\n"
        "\n"
        "## Decisions Log\n"
        "- 2026-04-20 APPROVE: foo\n"
    )
    return p


def test_read_section_returns_content(store: MemoryStore, sample_md: Path):
    content = store.read_section("kbtu", "marketer", "Brand & Voice")
    assert "Tone: casual" in content


def test_read_missing_section_raises(store: MemoryStore, sample_md: Path):
    with pytest.raises(SectionNotFoundError):
        store.read_section("kbtu", "marketer", "ICP")


def test_write_section_replaces_existing(store: MemoryStore, sample_md: Path):
    store.write_section("kbtu", "marketer", "Brand & Voice", "- Tone: formal\n")
    content = store.read_section("kbtu", "marketer", "Brand & Voice")
    assert "formal" in content
    assert "casual" not in content
    # Other sections preserved
    decisions = store.read_section("kbtu", "marketer", "Decisions Log")
    assert "APPROVE: foo" in decisions


def test_append_section_adds_at_end_of_section(store: MemoryStore, sample_md: Path):
    store.append_section("kbtu", "marketer", "Decisions Log", "- 2026-04-25 REJECT: bar")
    content = store.read_section("kbtu", "marketer", "Decisions Log")
    assert "APPROVE: foo" in content
    assert "REJECT: bar" in content


def test_read_full_returns_entire_file(store: MemoryStore, sample_md: Path):
    full = store.read_full("kbtu", "marketer")
    assert full.startswith("# Marketer Memory")


def test_write_to_nonexistent_section_creates_it(store: MemoryStore, sample_md: Path):
    store.write_section("kbtu", "marketer", "ICP", "- Students 18-22\n")
    assert "Students 18-22" in store.read_section("kbtu", "marketer", "ICP")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/unit/test_memory_markdown.py -v`
Expected: FAIL — `ModuleNotFoundError`.

- [ ] **Step 3: Write `mcp_servers/__init__.py`** (empty)

```python
```

- [ ] **Step 4: Write `mcp_servers/memory_markdown/__init__.py`**

```python
from mcp_servers.memory_markdown.server import MemoryStore, SectionNotFoundError

__all__ = ["MemoryStore", "SectionNotFoundError"]
```

- [ ] **Step 5: Write `mcp_servers/memory_markdown/server.py`**

```python
import re
from pathlib import Path

from fastmcp import FastMCP

from shared.config import get_settings


class SectionNotFoundError(Exception):
    pass


_HEADING_RE = re.compile(r"^##\s+(.+?)\s*$", re.MULTILINE)


class MemoryStore:
    """Filesystem-backed markdown memory store with H2 sections."""

    def __init__(self, data_dir: Path):
        self.data_dir = data_dir

    def _path(self, project: str, agent: str) -> Path:
        return self.data_dir / "projects" / project / f"{agent}.md"

    def _ensure_file(self, project: str, agent: str) -> Path:
        p = self._path(project, agent)
        p.parent.mkdir(parents=True, exist_ok=True)
        if not p.exists():
            p.write_text(f"# {agent.title()} Memory: {project}\n")
        return p

    def read_full(self, project: str, agent: str) -> str:
        return self._ensure_file(project, agent).read_text()

    def _split_sections(self, text: str) -> list[tuple[str | None, str]]:
        """Return list of (section_name_or_None, body_including_heading)."""
        positions = [(m.start(), m.group(1)) for m in _HEADING_RE.finditer(text)]
        if not positions:
            return [(None, text)]
        out: list[tuple[str | None, str]] = []
        if positions[0][0] > 0:
            out.append((None, text[: positions[0][0]]))
        for i, (start, name) in enumerate(positions):
            end = positions[i + 1][0] if i + 1 < len(positions) else len(text)
            out.append((name, text[start:end]))
        return out

    def read_section(self, project: str, agent: str, section: str) -> str:
        text = self.read_full(project, agent)
        for name, body in self._split_sections(text):
            if name == section:
                # Strip the heading line itself
                return body.split("\n", 1)[1] if "\n" in body else ""
        raise SectionNotFoundError(f"Section {section!r} not in {project}/{agent}.md")

    def write_section(self, project: str, agent: str, section: str, content: str) -> None:
        text = self.read_full(project, agent)
        sections = self._split_sections(text)
        new_block = f"## {section}\n{content if content.endswith(chr(10)) else content + chr(10)}"
        replaced = False
        rebuilt: list[str] = []
        for name, body in sections:
            if name == section:
                rebuilt.append(new_block)
                replaced = True
            else:
                rebuilt.append(body)
        if not replaced:
            rebuilt.append(new_block)
        out = "".join(rebuilt)
        if not out.endswith("\n"):
            out += "\n"
        self._path(project, agent).write_text(out)

    def append_section(self, project: str, agent: str, section: str, line: str) -> None:
        try:
            existing = self.read_section(project, agent, section)
        except SectionNotFoundError:
            existing = ""
        line_with_nl = line if line.endswith("\n") else line + "\n"
        self.write_section(project, agent, section, existing + line_with_nl)


# FastMCP exposure
mcp = FastMCP("memory-markdown")


def _store() -> MemoryStore:
    return MemoryStore(data_dir=get_settings().data_dir)


@mcp.tool
def read_section(project: str, agent: str, section: str) -> str:
    """Read content of an H2 section. Raises if missing."""
    return _store().read_section(project, agent, section)


@mcp.tool
def write_section(project: str, agent: str, section: str, content: str) -> dict:
    """Replace section content (creates section if missing)."""
    _store().write_section(project, agent, section, content)
    return {"ok": True}


@mcp.tool
def append_section(project: str, agent: str, section: str, line: str) -> dict:
    """Append a single line to a section (creates section if missing)."""
    _store().append_section(project, agent, section, line)
    return {"ok": True}


@mcp.tool
def read_full(project: str, agent: str) -> str:
    """Return the entire file contents."""
    return _store().read_full(project, agent)


if __name__ == "__main__":
    mcp.run()
```

- [ ] **Step 6: Run tests to verify pass**

Run: `uv run pytest tests/unit/test_memory_markdown.py -v`
Expected: 6 passed.

- [ ] **Step 7: Commit**

```bash
git add mcp_servers/memory_markdown/ mcp_servers/__init__.py tests/unit/test_memory_markdown.py
git commit -m "feat: memory-markdown MCP server with H2 section ops"
```

---

## Task 6: MCP server — queue-postgres

**Files:**
- Create: `mcp_servers/queue_postgres/__init__.py`
- Create: `mcp_servers/queue_postgres/server.py`
- Test: `tests/unit/test_queue_postgres.py`

Pure-async helpers, exposed both as Python functions (so worker/dashboard can import them) and as FastMCP tools. State machine: `pending → approved → published` and `pending → rejected`.

- [ ] **Step 1: Write the failing test**

```python
# tests/unit/test_queue_postgres.py
from datetime import datetime, timezone
from uuid import uuid4

import pytest

from mcp_servers.queue_postgres.server import (
    InvalidTransitionError,
    approve,
    enqueue_draft,
    list_pending,
    mark_published,
    reject,
)
from shared.db.models import AgentRun, Project


@pytest.fixture
async def project_and_run(session):
    p = Project(slug=f"t-{uuid4().hex[:4]}", display_name="T", status="active", channels_active=["x"])
    session.add(p)
    await session.flush()
    r = AgentRun(
        project_id=p.id,
        agent_type="marketer",
        trigger="manual",
        status="success",
        started_at=datetime.now(timezone.utc),
    )
    session.add(r)
    await session.commit()
    return p, r


async def test_enqueue_creates_pending_draft(session, project_and_run):
    p, r = project_and_run
    draft_id = await enqueue_draft(
        session,
        project_id=p.id,
        run_id=r.id,
        channel="x",
        topic="hello",
        content={"body": "hi"},
        hypothesis_tag="tone:casual",
    )
    rows = await list_pending(session, p.id)
    assert any(d.id == draft_id for d in rows)
    assert rows[0].status == "pending"


async def test_approve_transitions_to_approved(session, project_and_run):
    p, r = project_and_run
    draft_id = await enqueue_draft(
        session, project_id=p.id, run_id=r.id, channel="x", topic="t", content={"body": "x"}
    )
    await approve(session, draft_id, edited_content=None)
    rows = await list_pending(session, p.id)
    assert all(d.id != draft_id for d in rows)


async def test_reject_writes_notes_and_transitions(session, project_and_run):
    p, r = project_and_run
    draft_id = await enqueue_draft(
        session, project_id=p.id, run_id=r.id, channel="x", topic="t", content={"body": "x"}
    )
    await reject(session, draft_id, reason="too formal")
    # Re-fetch
    from shared.db.models import Draft
    d = await session.get(Draft, draft_id)
    assert d.status == "rejected"
    assert d.ceo_notes == "too formal"


async def test_mark_published_sets_external_id(session, project_and_run):
    p, r = project_and_run
    draft_id = await enqueue_draft(
        session, project_id=p.id, run_id=r.id, channel="x", topic="t", content={"body": "x"}
    )
    await approve(session, draft_id, edited_content=None)
    await mark_published(session, draft_id, external_id="tweet-12345")
    from shared.db.models import Draft
    d = await session.get(Draft, draft_id)
    assert d.status == "published"
    assert d.external_id == "tweet-12345"


async def test_cannot_approve_already_published(session, project_and_run):
    p, r = project_and_run
    draft_id = await enqueue_draft(
        session, project_id=p.id, run_id=r.id, channel="x", topic="t", content={"body": "x"}
    )
    await approve(session, draft_id, edited_content=None)
    await mark_published(session, draft_id, external_id="x1")
    with pytest.raises(InvalidTransitionError):
        await approve(session, draft_id, edited_content=None)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/unit/test_queue_postgres.py -v`
Expected: FAIL — `ModuleNotFoundError`.

- [ ] **Step 3: Write `mcp_servers/queue_postgres/__init__.py`**

```python
from mcp_servers.queue_postgres.server import (
    InvalidTransitionError,
    approve,
    enqueue_draft,
    list_pending,
    mark_published,
    reject,
)

__all__ = [
    "InvalidTransitionError",
    "approve",
    "enqueue_draft",
    "list_pending",
    "mark_published",
    "reject",
]
```

- [ ] **Step 4: Write `mcp_servers/queue_postgres/server.py`**

```python
from datetime import datetime, timezone
from uuid import UUID, uuid4

from fastmcp import FastMCP
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from shared.db.models import Draft
from shared.db.session import _get_factory


class InvalidTransitionError(Exception):
    pass


_ALLOWED: dict[str, set[str]] = {
    "pending": {"approved", "rejected"},
    "approved": {"published", "failed"},
    "rejected": set(),
    "published": set(),
    "failed": {"approved"},  # allow retry
}


async def enqueue_draft(
    session: AsyncSession,
    *,
    project_id: UUID,
    run_id: UUID,
    channel: str,
    topic: str,
    content: dict,
    hypothesis_tag: str | None = None,
    utm_link_id: UUID | None = None,
) -> UUID:
    d = Draft(
        id=uuid4(),
        project_id=project_id,
        run_id=run_id,
        channel=channel,
        status="pending",
        topic=topic,
        content=content,
        hypothesis_tag=hypothesis_tag,
        utm_link_id=utm_link_id,
    )
    session.add(d)
    await session.commit()
    return d.id


async def list_pending(session: AsyncSession, project_id: UUID) -> list[Draft]:
    result = await session.execute(
        select(Draft).where(Draft.project_id == project_id, Draft.status == "pending")
        .order_by(Draft.created_at.desc())
    )
    return list(result.scalars())


def _transition(current: str, target: str) -> None:
    if target not in _ALLOWED.get(current, set()):
        raise InvalidTransitionError(f"Cannot move from {current} to {target}")


async def approve(
    session: AsyncSession, draft_id: UUID, *, edited_content: dict | None
) -> None:
    d = await session.get(Draft, draft_id)
    if d is None:
        raise ValueError(f"draft {draft_id} not found")
    _transition(d.status, "approved")
    d.status = "approved"
    d.decided_at = datetime.now(timezone.utc)
    if edited_content is not None:
        d.edited_content = edited_content
    await session.commit()


async def reject(session: AsyncSession, draft_id: UUID, *, reason: str) -> None:
    d = await session.get(Draft, draft_id)
    if d is None:
        raise ValueError(f"draft {draft_id} not found")
    _transition(d.status, "rejected")
    d.status = "rejected"
    d.ceo_notes = reason
    d.decided_at = datetime.now(timezone.utc)
    await session.commit()


async def mark_published(session: AsyncSession, draft_id: UUID, *, external_id: str) -> None:
    d = await session.get(Draft, draft_id)
    if d is None:
        raise ValueError(f"draft {draft_id} not found")
    _transition(d.status, "published")
    d.status = "published"
    d.external_id = external_id
    d.published_at = datetime.now(timezone.utc)
    await session.commit()


# ---------- FastMCP wrapper ----------
mcp = FastMCP("queue-postgres")


async def _with_session(coro_factory):
    async with _get_factory()() as s:
        return await coro_factory(s)


@mcp.tool
async def mcp_enqueue_draft(
    project_id: str, run_id: str, channel: str, topic: str, content: dict,
    hypothesis_tag: str | None = None, utm_link_id: str | None = None,
) -> dict:
    pid = UUID(project_id); rid = UUID(run_id)
    uid = UUID(utm_link_id) if utm_link_id else None
    draft_id = await _with_session(
        lambda s: enqueue_draft(
            s, project_id=pid, run_id=rid, channel=channel, topic=topic,
            content=content, hypothesis_tag=hypothesis_tag, utm_link_id=uid,
        )
    )
    return {"ok": True, "draft_id": str(draft_id)}


@mcp.tool
async def mcp_list_pending(project_id: str) -> list[dict]:
    pid = UUID(project_id)
    rows = await _with_session(lambda s: list_pending(s, pid))
    return [
        {
            "id": str(d.id), "channel": d.channel, "topic": d.topic,
            "content": d.content, "hypothesis_tag": d.hypothesis_tag,
            "created_at": d.created_at.isoformat() if d.created_at else None,
        }
        for d in rows
    ]


@mcp.tool
async def mcp_approve(draft_id: str, edited_content: dict | None = None) -> dict:
    await _with_session(
        lambda s: approve(s, UUID(draft_id), edited_content=edited_content)
    )
    return {"ok": True}


@mcp.tool
async def mcp_reject(draft_id: str, reason: str) -> dict:
    await _with_session(lambda s: reject(s, UUID(draft_id), reason=reason))
    return {"ok": True}


@mcp.tool
async def mcp_mark_published(draft_id: str, external_id: str) -> dict:
    await _with_session(
        lambda s: mark_published(s, UUID(draft_id), external_id=external_id)
    )
    return {"ok": True}


if __name__ == "__main__":
    mcp.run()
```

- [ ] **Step 5: Run tests to verify pass**

Run: `uv run pytest tests/unit/test_queue_postgres.py -v`
Expected: 5 passed.

- [ ] **Step 6: Commit**

```bash
git add mcp_servers/queue_postgres/ tests/unit/test_queue_postgres.py
git commit -m "feat: queue-postgres MCP with state-machine transitions"
```

---

## Task 7: MCP server — search-tavily (with dedup)

**Files:**
- Create: `mcp_servers/search_tavily/__init__.py`
- Create: `mcp_servers/search_tavily/server.py`
- Test: `tests/unit/test_search_tavily.py`

Wraps Tavily SDK, deduplicates against `research_seen` per project.

- [ ] **Step 1: Write the failing test**

```python
# tests/unit/test_search_tavily.py
import hashlib
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import pytest

from mcp_servers.search_tavily.server import SearchService
from shared.db.models import Project, ResearchSeen


@pytest.fixture
async def project(session):
    p = Project(slug=f"t-{uuid4().hex[:4]}", display_name="T",
                status="active", channels_active=["x"])
    session.add(p)
    await session.commit()
    return p


async def test_dedups_already_seen_urls(session, project):
    seen_url = "https://example.com/a"
    session.add(ResearchSeen(
        project_id=project.id,
        url_hash=hashlib.sha256(seen_url.encode()).hexdigest()[:64],
        url=seen_url,
    ))
    await session.commit()

    fake_tavily = AsyncMock()
    fake_tavily.search.return_value = {
        "results": [
            {"url": seen_url, "title": "A", "content": "old"},
            {"url": "https://example.com/b", "title": "B", "content": "new"},
        ]
    }

    svc = SearchService(client=fake_tavily)
    new_results = await svc.search_dedup(session, project_id=project.id, query="q")

    urls = [r["url"] for r in new_results]
    assert seen_url not in urls
    assert "https://example.com/b" in urls


async def test_marks_new_urls_as_seen(session, project):
    fake_tavily = AsyncMock()
    fake_tavily.search.return_value = {
        "results": [{"url": "https://x.com/c", "title": "C", "content": "..."}]
    }
    svc = SearchService(client=fake_tavily)
    await svc.search_dedup(session, project_id=project.id, query="q")

    from sqlalchemy import select
    rows = (await session.execute(select(ResearchSeen).where(ResearchSeen.project_id == project.id))).scalars().all()
    assert any(r.url == "https://x.com/c" for r in rows)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/unit/test_search_tavily.py -v`
Expected: FAIL — `ModuleNotFoundError`.

- [ ] **Step 3: Write `mcp_servers/search_tavily/__init__.py`**

```python
from mcp_servers.search_tavily.server import SearchService

__all__ = ["SearchService"]
```

- [ ] **Step 4: Write `mcp_servers/search_tavily/server.py`**

```python
import hashlib
from typing import Protocol
from uuid import UUID

from fastmcp import FastMCP
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from tavily import AsyncTavilyClient

from shared.config import get_settings
from shared.db.models import ResearchSeen
from shared.db.session import _get_factory


class _TavilyLike(Protocol):
    async def search(self, query: str, max_results: int = 5) -> dict: ...


def _hash(url: str) -> str:
    return hashlib.sha256(url.encode()).hexdigest()[:64]


class SearchService:
    def __init__(self, client: _TavilyLike):
        self.client = client

    async def search_dedup(
        self, session: AsyncSession, *, project_id: UUID, query: str, max_results: int = 5
    ) -> list[dict]:
        raw = await self.client.search(query=query, max_results=max_results)
        results = raw.get("results", [])
        if not results:
            return []
        hashes = [_hash(r["url"]) for r in results]
        existing_q = await session.execute(
            select(ResearchSeen.url_hash).where(
                ResearchSeen.project_id == project_id, ResearchSeen.url_hash.in_(hashes)
            )
        )
        seen = set(existing_q.scalars())
        new_results = [r for r, h in zip(results, hashes) if h not in seen]
        for r in new_results:
            session.add(ResearchSeen(
                project_id=project_id, url=r["url"], url_hash=_hash(r["url"])
            ))
        await session.commit()
        return new_results


# FastMCP wrapper
mcp = FastMCP("search-tavily")


def _service() -> SearchService:
    client = AsyncTavilyClient(api_key=get_settings().tavily_api_key)
    return SearchService(client=client)


@mcp.tool
async def search(project_id: str, query: str, max_results: int = 5) -> list[dict]:
    """Web search with project-scoped deduplication."""
    pid = UUID(project_id)
    async with _get_factory()() as s:
        return await _service().search_dedup(s, project_id=pid, query=query, max_results=max_results)


if __name__ == "__main__":
    mcp.run()
```

- [ ] **Step 5: Run tests to verify pass**

Run: `uv run pytest tests/unit/test_search_tavily.py -v`
Expected: 2 passed.

- [ ] **Step 6: Commit**

```bash
git add mcp_servers/search_tavily/ tests/unit/test_search_tavily.py
git commit -m "feat: search-tavily MCP with project-scoped dedup"
```

---

## Task 8: MCP server — shortener-utm

**Files:**
- Create: `mcp_servers/shortener_utm/__init__.py`
- Create: `mcp_servers/shortener_utm/server.py`
- Test: `tests/unit/test_shortener_utm.py`

`create_short` makes a row in `utm_links` with a 6-char base62 short code. `get_clicks` aggregates clicks since a timestamp. The actual `/r/<code>` redirect handler lives in dashboard (Task 13) — this server only manages records.

- [ ] **Step 1: Write the failing test**

```python
# tests/unit/test_shortener_utm.py
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest

from mcp_servers.shortener_utm.server import build_target_url, create_short, get_clicks
from shared.db.models import Click, Project, UtmLink


@pytest.fixture
async def project(session):
    p = Project(slug=f"t-{uuid4().hex[:4]}", display_name="T",
                status="active", channels_active=["x"])
    session.add(p)
    await session.commit()
    return p


def test_build_target_url_appends_utm():
    out = build_target_url("https://kbtu.bot", source="x", medium="post", campaign="w17")
    assert "utm_source=x" in out
    assert "utm_medium=post" in out
    assert "utm_campaign=w17" in out


def test_build_target_url_preserves_existing_query():
    out = build_target_url("https://kbtu.bot/?ref=foo", source="x", medium="m", campaign="c")
    assert "ref=foo" in out
    assert "utm_source=x" in out


async def test_create_short_returns_unique_code(session, project):
    a = await create_short(session, project_id=project.id, target_url="https://a.com",
                            source="x", medium="post", campaign="w17")
    b = await create_short(session, project_id=project.id, target_url="https://b.com",
                            source="x", medium="post", campaign="w17")
    assert a.short_code != b.short_code
    assert len(a.short_code) == 6


async def test_get_clicks_aggregates_since_window(session, project):
    link = await create_short(session, project_id=project.id, target_url="https://x.com",
                               source="x", medium="m", campaign="c")
    now = datetime.now(timezone.utc)
    session.add(Click(utm_link_id=link.id, ts=now - timedelta(days=10)))
    session.add(Click(utm_link_id=link.id, ts=now - timedelta(hours=1)))
    session.add(Click(utm_link_id=link.id, ts=now - timedelta(minutes=5)))
    await session.commit()

    cnt = await get_clicks(session, link.id, since=now - timedelta(days=1))
    assert cnt == 2
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/unit/test_shortener_utm.py -v`
Expected: FAIL — `ModuleNotFoundError`.

- [ ] **Step 3: Write `mcp_servers/shortener_utm/__init__.py`**

```python
from mcp_servers.shortener_utm.server import (
    build_target_url,
    create_short,
    get_clicks,
)

__all__ = ["build_target_url", "create_short", "get_clicks"]
```

- [ ] **Step 4: Write `mcp_servers/shortener_utm/server.py`**

```python
import secrets
import string
from datetime import datetime
from urllib.parse import urlencode, urlparse, urlunparse, parse_qsl
from uuid import UUID

from fastmcp import FastMCP
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from shared.db.models import Click, UtmLink
from shared.db.session import _get_factory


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
        select(func.count(Click.id)).where(
            Click.utm_link_id == utm_link_id, Click.ts >= since
        )
    )
    return int(result.scalar() or 0)


# FastMCP wrapper
mcp = FastMCP("shortener-utm")


@mcp.tool
async def mcp_create_short(
    project_id: str, target_url: str, source: str, medium: str, campaign: str,
    draft_id: str | None = None,
) -> dict:
    pid = UUID(project_id)
    did = UUID(draft_id) if draft_id else None
    async with _get_factory()() as s:
        link = await create_short(
            s, project_id=pid, target_url=target_url,
            source=source, medium=medium, campaign=campaign, draft_id=did,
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
```

- [ ] **Step 5: Run tests to verify pass**

Run: `uv run pytest tests/unit/test_shortener_utm.py -v`
Expected: 4 passed.

- [ ] **Step 6: Commit**

```bash
git add mcp_servers/shortener_utm/ tests/unit/test_shortener_utm.py
git commit -m "feat: shortener-utm MCP with collision-safe code allocation"
```

---

## Task 9: MCP server — publisher-x

**Files:**
- Create: `mcp_servers/publisher_x/__init__.py`
- Create: `mcp_servers/publisher_x/server.py`
- Test: `tests/unit/test_publisher_x.py`

Wraps Tweepy v2 Client. Returns structured errors. Real network calls are NOT made in tests — we mock the client.

- [ ] **Step 1: Write the failing test**

```python
# tests/unit/test_publisher_x.py
from unittest.mock import MagicMock

import pytest

from mcp_servers.publisher_x.server import PublishError, XPublisher


def test_post_tweet_returns_external_id():
    fake_resp = MagicMock()
    fake_resp.data = {"id": "1234567890"}
    fake_client = MagicMock()
    fake_client.create_tweet.return_value = fake_resp

    pub = XPublisher(client=fake_client)
    out = pub.post_tweet("hello world")
    assert out == {"ok": True, "external_id": "1234567890"}
    fake_client.create_tweet.assert_called_once_with(text="hello world")


def test_post_tweet_raises_on_too_long():
    pub = XPublisher(client=MagicMock())
    with pytest.raises(PublishError):
        pub.post_tweet("a" * 281)


def test_post_tweet_translates_api_error():
    fake_client = MagicMock()
    fake_client.create_tweet.side_effect = RuntimeError("rate limit exceeded")
    pub = XPublisher(client=fake_client)
    with pytest.raises(PublishError) as exc:
        pub.post_tweet("hi")
    assert "rate limit" in str(exc.value).lower()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/unit/test_publisher_x.py -v`
Expected: FAIL — `ModuleNotFoundError`.

- [ ] **Step 3: Write `mcp_servers/publisher_x/__init__.py`**

```python
from mcp_servers.publisher_x.server import PublishError, XPublisher

__all__ = ["PublishError", "XPublisher"]
```

- [ ] **Step 4: Write `mcp_servers/publisher_x/server.py`**

```python
from typing import Any

import tweepy
from fastmcp import FastMCP

from shared.config import get_settings


class PublishError(Exception):
    pass


class XPublisher:
    def __init__(self, client: Any):
        self.client = client

    def post_tweet(self, text: str) -> dict:
        if len(text) > 280:
            raise PublishError(f"tweet too long: {len(text)} chars (max 280)")
        try:
            resp = self.client.create_tweet(text=text)
        except Exception as e:
            raise PublishError(str(e)) from e
        tid = resp.data.get("id") if hasattr(resp, "data") and resp.data else None
        if not tid:
            raise PublishError(f"unexpected response shape: {resp!r}")
        return {"ok": True, "external_id": str(tid)}


mcp = FastMCP("publisher-x")


def _publisher() -> XPublisher:
    s = get_settings()
    client = tweepy.Client(
        consumer_key=s.x_api_key,
        consumer_secret=s.x_api_secret,
        access_token=s.x_access_token,
        access_token_secret=s.x_access_token_secret,
    )
    return XPublisher(client=client)


@mcp.tool
def post_tweet(text: str) -> dict:
    """Post a tweet. Returns {ok, external_id} on success, raises on failure."""
    try:
        return _publisher().post_tweet(text)
    except PublishError as e:
        return {"ok": False, "error_code": "publish_failed", "message": str(e)}


if __name__ == "__main__":
    mcp.run()
```

- [ ] **Step 5: Run tests to verify pass**

Run: `uv run pytest tests/unit/test_publisher_x.py -v`
Expected: 3 passed.

- [ ] **Step 6: Commit**

```bash
git add mcp_servers/publisher_x/ tests/unit/test_publisher_x.py
git commit -m "feat: publisher-x MCP wrapping Tweepy with structured errors"
```

---

## Task 10: Worker — MCP client wrapper and graph state

**Files:**
- Create: `apps/__init__.py`
- Create: `apps/worker/__init__.py`
- Create: `apps/worker/mcp_client.py`
- Create: `apps/worker/graphs/__init__.py`
- Create: `apps/worker/nodes/__init__.py`
- Create: `apps/worker/state.py`

For Plan 1 we import MCP servers in-process (faster, less infrastructure). Each MCP package already exposes plain Python functions alongside the FastMCP tools — we use the Python functions directly. In Plan 6 (or earlier if needed) we can switch to remote MCP via FastMCP `Client`.

- [ ] **Step 1: Write `apps/__init__.py`** (empty)

```python
```

- [ ] **Step 2: Write `apps/worker/__init__.py`** (empty)

```python
```

- [ ] **Step 3: Write `apps/worker/graphs/__init__.py`** (empty)

```python
```

- [ ] **Step 4: Write `apps/worker/nodes/__init__.py`** (empty)

```python
```

- [ ] **Step 5: Write `apps/worker/state.py`**

```python
from typing import TypedDict
from uuid import UUID


class MarketerState(TypedDict, total=False):
    """LangGraph state for the marketer cron-tick graph."""
    project_id: UUID
    project_slug: str
    run_id: UUID
    memory_full: str
    ceo_inputs: list[str]
    research: list[dict]
    chosen_topic: str
    chosen_hypothesis: str
    draft_x: dict
    enqueued_draft_ids: list[UUID]
```

- [ ] **Step 6: Write `apps/worker/mcp_client.py`**

```python
"""Plan 1: in-process re-exports of MCP server pure-Python entry points.

In Plan 6 we may swap to a remote FastMCP client. This module is the
single import surface so individual nodes don't depend on package paths.
"""
from mcp_servers.memory_markdown.server import MemoryStore
from mcp_servers.queue_postgres.server import (
    enqueue_draft,
    list_pending,
    approve,
    reject,
    mark_published,
)
from mcp_servers.search_tavily.server import SearchService
from mcp_servers.shortener_utm.server import create_short, get_clicks
from mcp_servers.publisher_x.server import PublishError, XPublisher

__all__ = [
    "MemoryStore",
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

- [ ] **Step 7: Smoke test imports**

Run: `uv run python -c "from apps.worker.mcp_client import MemoryStore, enqueue_draft; print('ok')"`
Expected: `ok`.

- [ ] **Step 8: Commit**

```bash
git add apps/
git commit -m "feat: worker MCP client surface and graph state type"
```

---

## Task 11: Worker — `load_context` node

**Files:**
- Create: `apps/worker/nodes/load_context.py`
- Test: `tests/unit/test_load_context_node.py`

Reads full marketer.md, fetches recent drafts/decisions for in-context learning, returns updated state.

- [ ] **Step 1: Write the failing test**

```python
# tests/unit/test_load_context_node.py
from pathlib import Path
from uuid import uuid4

import pytest

from apps.worker.nodes.load_context import load_context_node
from apps.worker.state import MarketerState


@pytest.fixture
def memory_dir(tmp_path: Path) -> Path:
    p = tmp_path / "projects" / "kbtu-bot" / "marketer.md"
    p.parent.mkdir(parents=True)
    p.write_text(
        "# Marketer Memory: kbtu-bot\n\n"
        "## Brand & Voice\n- Tone: casual\n\n"
        "## ICP\n- Students\n"
    )
    return tmp_path


async def test_load_context_returns_full_memory(memory_dir, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(memory_dir))
    # clear settings cache
    from shared.config import get_settings
    get_settings.cache_clear()

    state: MarketerState = {
        "project_id": uuid4(), "project_slug": "kbtu-bot", "run_id": uuid4(),
    }
    out = await load_context_node(state)
    assert "Tone: casual" in out["memory_full"]
    assert "Students" in out["memory_full"]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/unit/test_load_context_node.py -v`
Expected: FAIL — `ModuleNotFoundError`.

- [ ] **Step 3: Write `apps/worker/nodes/load_context.py`**

```python
from apps.worker.mcp_client import MemoryStore
from apps.worker.state import MarketerState
from shared.config import get_settings


async def load_context_node(state: MarketerState) -> dict:
    store = MemoryStore(data_dir=get_settings().data_dir)
    memory_full = store.read_full(state["project_slug"], "marketer")
    return {"memory_full": memory_full}
```

- [ ] **Step 4: Run tests to verify pass**

Run: `uv run pytest tests/unit/test_load_context_node.py -v`
Expected: 1 passed.

- [ ] **Step 5: Commit**

```bash
git add apps/worker/nodes/load_context.py tests/unit/test_load_context_node.py
git commit -m "feat: load_context node reads marketer.md"
```

---

## Task 12: Worker — `research` node

**Files:**
- Create: `apps/worker/nodes/research.py`
- Test: `tests/unit/test_research_node.py`

Issues 1 search query derived from memory + ceo_inputs, returns dedup'd results, appends summaries to memory.

- [ ] **Step 1: Write the failing test**

```python
# tests/unit/test_research_node.py
from pathlib import Path
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from apps.worker.nodes.research import research_node
from apps.worker.state import MarketerState
from shared.db.models import Project


@pytest.fixture
async def project(session):
    p = Project(slug="kbtu-bot", display_name="K", status="active", channels_active=["x"])
    session.add(p)
    await session.commit()
    return p


async def test_research_node_calls_search_service_and_returns_results(
    session, project, tmp_path: Path, monkeypatch
):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    from shared.config import get_settings
    get_settings.cache_clear()

    md = tmp_path / "projects" / "kbtu-bot" / "marketer.md"
    md.parent.mkdir(parents=True)
    md.write_text(
        "# Marketer Memory: kbtu-bot\n\n"
        "## Content Strategy\n- Pillars: AI tutoring, student life\n"
    )

    fake_search = AsyncMock(return_value=[
        {"url": "https://a.com", "title": "AI tutoring news", "content": "..."},
    ])
    state: MarketerState = {
        "project_id": project.id, "project_slug": "kbtu-bot",
        "run_id": uuid4(), "ceo_inputs": [],
        "memory_full": md.read_text(),
    }
    out = await research_node(state, search_fn=fake_search, db_session=session)
    assert len(out["research"]) == 1
    assert out["research"][0]["url"] == "https://a.com"
    fake_search.assert_called_once()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/unit/test_research_node.py -v`
Expected: FAIL — `ModuleNotFoundError`.

- [ ] **Step 3: Write `apps/worker/nodes/research.py`**

```python
from collections.abc import Awaitable, Callable
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from apps.worker.mcp_client import MemoryStore, SearchService
from apps.worker.state import MarketerState
from shared.config import get_settings


SearchFn = Callable[..., Awaitable[list[dict]]]


def _derive_query(memory_full: str, ceo_inputs: list[str]) -> str:
    """Heuristic: take Content Strategy + most recent CEO input."""
    pillars = ""
    for line in memory_full.splitlines():
        if line.strip().lower().startswith("- pillars"):
            pillars = line.split(":", 1)[1].strip() if ":" in line else ""
            break
    latest = ceo_inputs[-1] if ceo_inputs else ""
    base = pillars or "trends in education technology"
    return f"{base} {latest}".strip()


async def research_node(
    state: MarketerState,
    *,
    search_fn: SearchFn | None = None,
    db_session: AsyncSession | None = None,
) -> dict:
    """Run a single web search, dedup, and store summary into memory."""
    query = _derive_query(state.get("memory_full", ""), state.get("ceo_inputs", []))

    if search_fn is None:
        from tavily import AsyncTavilyClient
        client = AsyncTavilyClient(api_key=get_settings().tavily_api_key)
        svc = SearchService(client=client)
        async def _default_fn(**kw: Any) -> list[dict]:
            from shared.db.session import _get_factory
            async with _get_factory()() as s:
                return await svc.search_dedup(s, project_id=kw["project_id"], query=kw["query"])
        search_fn = _default_fn

    if db_session is not None:
        from tavily import AsyncTavilyClient
        svc = SearchService(client=AsyncTavilyClient(api_key=get_settings().tavily_api_key))
        results = await svc.search_dedup(db_session, project_id=state["project_id"], query=query)
    else:
        results = await search_fn(project_id=state["project_id"], query=query)

    if results:
        store = MemoryStore(data_dir=get_settings().data_dir)
        from datetime import date
        bullet = f"- {date.today().isoformat()} q={query!r}: {len(results)} new sources"
        store.append_section(state["project_slug"], "marketer", "Research Notes", bullet)

    return {"research": results}
```

Note: When `db_session` is passed (test mode), we use the real `SearchService` with whatever client mock has been monkeypatched. When called in production (`db_session=None`) we open our own session. The test passes `search_fn` for clarity but the test calls `research_node` with `db_session=session` and uses `monkeypatch` on the search service via `unittest.mock`.

Refine the test to reflect this — replace test step 1 with simpler pattern:

Actually, redo the test to be more aligned with the implementation: instead of `search_fn`, mock `SearchService.search_dedup`:

```python
# tests/unit/test_research_node.py (replace)
from pathlib import Path
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import pytest

from apps.worker.nodes.research import research_node
from apps.worker.state import MarketerState
from shared.db.models import Project


@pytest.fixture
async def project(session):
    p = Project(slug="kbtu-bot", display_name="K", status="active", channels_active=["x"])
    session.add(p)
    await session.commit()
    return p


async def test_research_node_runs_search_and_writes_memory(
    session, project, tmp_path: Path, monkeypatch
):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    from shared.config import get_settings
    get_settings.cache_clear()

    md = tmp_path / "projects" / "kbtu-bot" / "marketer.md"
    md.parent.mkdir(parents=True)
    md.write_text(
        "# Marketer Memory: kbtu-bot\n\n## Content Strategy\n- Pillars: AI tutoring\n"
    )

    fake_results = [{"url": "https://a.com", "title": "x", "content": "y"}]

    state: MarketerState = {
        "project_id": project.id, "project_slug": "kbtu-bot",
        "run_id": uuid4(), "ceo_inputs": [],
        "memory_full": md.read_text(),
    }

    with patch("apps.worker.nodes.research.SearchService.search_dedup",
               AsyncMock(return_value=fake_results)):
        out = await research_node(state, db_session=session)

    assert out["research"] == fake_results
    # Memory updated
    assert "Research Notes" in md.read_text()
```

And drop `search_fn` parameter from the implementation — simpler to mock the class method directly:

```python
# apps/worker/nodes/research.py (final)
from datetime import date

from sqlalchemy.ext.asyncio import AsyncSession
from tavily import AsyncTavilyClient

from apps.worker.mcp_client import MemoryStore, SearchService
from apps.worker.state import MarketerState
from shared.config import get_settings
from shared.db.session import _get_factory


def _derive_query(memory_full: str, ceo_inputs: list[str]) -> str:
    pillars = ""
    for line in memory_full.splitlines():
        if line.strip().lower().startswith("- pillars"):
            pillars = line.split(":", 1)[1].strip() if ":" in line else ""
            break
    latest = ceo_inputs[-1] if ceo_inputs else ""
    base = pillars or "trends in education technology"
    return f"{base} {latest}".strip()


async def research_node(
    state: MarketerState,
    *,
    db_session: AsyncSession | None = None,
) -> dict:
    query = _derive_query(state.get("memory_full", ""), state.get("ceo_inputs", []))
    svc = SearchService(client=AsyncTavilyClient(api_key=get_settings().tavily_api_key))

    if db_session is not None:
        results = await svc.search_dedup(db_session, project_id=state["project_id"], query=query)
    else:
        async with _get_factory()() as s:
            results = await svc.search_dedup(s, project_id=state["project_id"], query=query)

    if results:
        store = MemoryStore(data_dir=get_settings().data_dir)
        bullet = f"- {date.today().isoformat()} q={query!r}: {len(results)} new sources"
        store.append_section(state["project_slug"], "marketer", "Research Notes", bullet)

    return {"research": results}
```

- [ ] **Step 4: Run test to verify pass**

Run: `uv run pytest tests/unit/test_research_node.py -v`
Expected: 1 passed.

- [ ] **Step 5: Commit**

```bash
git add apps/worker/nodes/research.py tests/unit/test_research_node.py
git commit -m "feat: research node with query derivation and memory write"
```

---

## Task 13: Worker — `strategize` node (LLM call)

**Files:**
- Create: `apps/worker/nodes/strategize.py`
- Test: `tests/unit/test_strategize_node.py`

Picks 1 topic + 1 hypothesis_tag based on memory and research. Uses Anthropic via langchain. Tested with a mock LLM.

- [ ] **Step 1: Write the failing test**

```python
# tests/unit/test_strategize_node.py
import json
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import pytest

from apps.worker.nodes.strategize import strategize_node
from apps.worker.state import MarketerState


async def test_strategize_returns_topic_and_hypothesis():
    fake_resp = type("Msg", (), {"content": json.dumps({
        "topic": "Onboarding flow that students actually finish",
        "hypothesis": "tone:casual",
    })})()

    state: MarketerState = {
        "project_id": uuid4(), "project_slug": "kbtu-bot",
        "run_id": uuid4(),
        "memory_full": "## Brand & Voice\n- Tone: casual\n",
        "research": [{"url": "https://a", "title": "x", "content": "y"}],
    }
    with patch("apps.worker.nodes.strategize._invoke_llm", AsyncMock(return_value=fake_resp)):
        out = await strategize_node(state)

    assert out["chosen_topic"] == "Onboarding flow that students actually finish"
    assert out["chosen_hypothesis"] == "tone:casual"


async def test_strategize_handles_malformed_json_gracefully():
    fake_resp = type("Msg", (), {"content": "not json at all"})()
    state: MarketerState = {
        "project_id": uuid4(), "project_slug": "kbtu-bot",
        "run_id": uuid4(), "memory_full": "", "research": [],
    }
    with patch("apps.worker.nodes.strategize._invoke_llm", AsyncMock(return_value=fake_resp)):
        out = await strategize_node(state)
    # Falls back to a generic topic, not None
    assert out["chosen_topic"]
    assert out["chosen_hypothesis"] == "tone:casual"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/unit/test_strategize_node.py -v`
Expected: FAIL — `ModuleNotFoundError`.

- [ ] **Step 3: Write `apps/worker/nodes/strategize.py`**

```python
import json

from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage, SystemMessage

from apps.worker.state import MarketerState
from shared.config import get_settings


_SYSTEM = """You are the strategize-node of a marketer agent.
Given the agent's memory file and fresh research results, pick ONE topic and ONE hypothesis tag for today's content.

Output strictly valid JSON:
{"topic": "<one-sentence topic>", "hypothesis": "<tag like tone:casual or format:hook>"}

Rules:
- Honor Brand & Voice constraints from memory.
- Avoid topics that match recent REJECT entries in Decisions Log.
- Prefer hypotheses with high recent CTR in Performance Log.
- If you have no data, default to hypothesis="tone:casual"."""


def _llm() -> ChatAnthropic:
    return ChatAnthropic(model="claude-haiku-4-5-20251001", temperature=0.4)


async def _invoke_llm(memory_full: str, research: list[dict]):
    msg = HumanMessage(content=(
        f"## MEMORY\n{memory_full}\n\n"
        f"## RESEARCH ({len(research)} items)\n"
        + "\n".join(f"- {r.get('title','')}: {r.get('url','')}" for r in research[:5])
    ))
    return await _llm().ainvoke([SystemMessage(content=_SYSTEM), msg])


async def strategize_node(state: MarketerState) -> dict:
    resp = await _invoke_llm(state.get("memory_full", ""), state.get("research", []))
    raw = resp.content if isinstance(resp.content, str) else str(resp.content)
    try:
        parsed = json.loads(raw)
        topic = str(parsed.get("topic") or "Why our product matters this week")
        hypothesis = str(parsed.get("hypothesis") or "tone:casual")
    except json.JSONDecodeError:
        topic = "Why our product matters this week"
        hypothesis = "tone:casual"
    return {"chosen_topic": topic, "chosen_hypothesis": hypothesis}
```

- [ ] **Step 4: Run tests to verify pass**

Run: `uv run pytest tests/unit/test_strategize_node.py -v`
Expected: 2 passed.

- [ ] **Step 5: Commit**

```bash
git add apps/worker/nodes/strategize.py tests/unit/test_strategize_node.py
git commit -m "feat: strategize node picks topic + hypothesis via LLM"
```

---

## Task 14: Worker — `draft_x` node

**Files:**
- Create: `apps/worker/nodes/draft_x.py`
- Test: `tests/unit/test_draft_x_node.py`

Generates one ≤280-char tweet body, validates via XContent schema.

- [ ] **Step 1: Write the failing test**

```python
# tests/unit/test_draft_x_node.py
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import pytest

from apps.worker.nodes.draft_x import draft_x_node
from apps.worker.state import MarketerState


async def test_draft_x_emits_valid_xcontent():
    fake_resp = type("Msg", (), {"content": "Build for one student. Ship before lunch. /start"})()

    state: MarketerState = {
        "project_id": uuid4(), "project_slug": "kbtu-bot",
        "run_id": uuid4(),
        "memory_full": "## Brand & Voice\n- Tone: casual\n",
        "research": [],
        "chosen_topic": "Onboarding for students",
        "chosen_hypothesis": "tone:casual",
    }
    with patch("apps.worker.nodes.draft_x._invoke_llm", AsyncMock(return_value=fake_resp)):
        out = await draft_x_node(state)

    assert "body" in out["draft_x"]
    assert len(out["draft_x"]["body"]) <= 280


async def test_draft_x_truncates_oversize_output():
    fake_resp = type("Msg", (), {"content": "a" * 500})()
    state: MarketerState = {
        "project_id": uuid4(), "project_slug": "kbtu-bot",
        "run_id": uuid4(),
        "memory_full": "", "research": [],
        "chosen_topic": "t", "chosen_hypothesis": "tone:casual",
    }
    with patch("apps.worker.nodes.draft_x._invoke_llm", AsyncMock(return_value=fake_resp)):
        out = await draft_x_node(state)
    assert len(out["draft_x"]["body"]) <= 280
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/unit/test_draft_x_node.py -v`
Expected: FAIL — `ModuleNotFoundError`.

- [ ] **Step 3: Write `apps/worker/nodes/draft_x.py`**

```python
from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage, SystemMessage

from apps.worker.state import MarketerState
from shared.schemas.drafts import XContent


_SYSTEM = """You write a single tweet (≤ 280 characters).
Honor the Brand & Voice from memory and the chosen hypothesis.
Output ONLY the tweet text. No quotes, no preamble, no hashtags unless they fit."""


def _llm() -> ChatAnthropic:
    return ChatAnthropic(model="claude-haiku-4-5-20251001", temperature=0.7)


async def _invoke_llm(memory_full: str, topic: str, hypothesis: str):
    msg = HumanMessage(content=(
        f"## MEMORY\n{memory_full}\n\n"
        f"## TOPIC\n{topic}\n\n"
        f"## HYPOTHESIS\n{hypothesis}\n\n"
        "Write the tweet now."
    ))
    return await _llm().ainvoke([SystemMessage(content=_SYSTEM), msg])


async def draft_x_node(state: MarketerState) -> dict:
    resp = await _invoke_llm(
        state.get("memory_full", ""),
        state["chosen_topic"],
        state["chosen_hypothesis"],
    )
    raw = resp.content if isinstance(resp.content, str) else str(resp.content)
    body = raw.strip().strip('"').strip("'")
    if len(body) > 280:
        body = body[:277] + "..."
    validated = XContent(body=body)
    return {"draft_x": validated.model_dump()}
```

- [ ] **Step 4: Run tests to verify pass**

Run: `uv run pytest tests/unit/test_draft_x_node.py -v`
Expected: 2 passed.

- [ ] **Step 5: Commit**

```bash
git add apps/worker/nodes/draft_x.py tests/unit/test_draft_x_node.py
git commit -m "feat: draft_x node generates validated tweet body"
```

---

## Task 15: Worker — `enqueue` node (creates UTM + draft row)

**Files:**
- Create: `apps/worker/nodes/enqueue.py`
- Test: `tests/integration/test_enqueue_node.py`

Creates UTM short link, persists draft with `utm_link_id`, returns IDs in state.

- [ ] **Step 1: Write the failing test**

```python
# tests/integration/test_enqueue_node.py
from datetime import datetime, timezone
from uuid import uuid4

import pytest

from apps.worker.nodes.enqueue import enqueue_node
from apps.worker.state import MarketerState
from shared.db.models import AgentRun, Draft, Project, UtmLink


@pytest.fixture
async def project_and_run(session):
    p = Project(slug="kbtu-bot", display_name="K", status="active", channels_active=["x"])
    session.add(p); await session.flush()
    r = AgentRun(project_id=p.id, agent_type="marketer", trigger="cron",
                 status="running", started_at=datetime.now(timezone.utc))
    session.add(r); await session.commit()
    return p, r


async def test_enqueue_creates_utm_and_pending_draft(session, project_and_run):
    p, r = project_and_run
    state: MarketerState = {
        "project_id": p.id, "project_slug": "kbtu-bot", "run_id": r.id,
        "chosen_topic": "Onboarding", "chosen_hypothesis": "tone:casual",
        "draft_x": {"body": "Hello world. <link>"},
    }
    out = await enqueue_node(state, db_session=session, target_url="https://kbtu.bot")
    assert len(out["enqueued_draft_ids"]) == 1

    from sqlalchemy import select
    drafts = (await session.execute(select(Draft))).scalars().all()
    assert len(drafts) == 1
    assert drafts[0].status == "pending"
    assert drafts[0].channel == "x"
    assert drafts[0].utm_link_id is not None

    utm = (await session.execute(select(UtmLink))).scalars().all()
    assert len(utm) == 1
    assert "utm_source=x" in utm[0].target_url
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/integration/test_enqueue_node.py -v`
Expected: FAIL — `ModuleNotFoundError`.

- [ ] **Step 3: Write `apps/worker/nodes/enqueue.py`**

```python
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from apps.worker.mcp_client import create_short, enqueue_draft
from apps.worker.state import MarketerState
from shared.config import get_settings
from shared.db.session import _get_factory


def _campaign_tag() -> str:
    return f"w{datetime.now(timezone.utc).isocalendar().week:02d}"


async def _do_enqueue(
    state: MarketerState, session: AsyncSession, target_url: str
) -> list:
    out_ids = []
    if "draft_x" in state and state["draft_x"]:
        link = await create_short(
            session,
            project_id=state["project_id"],
            target_url=target_url,
            source="x",
            medium="post",
            campaign=_campaign_tag(),
        )
        # Replace `<link>` placeholder if present, else append
        body = state["draft_x"]["body"]
        full_short = f"{get_settings().shortener_base_url}/r/{link.short_code}"
        body = body.replace("<link>", full_short) if "<link>" in body else f"{body} {full_short}"
        if len(body) > 280:
            body = body[:280]
        content = {"body": body}

        draft_id = await enqueue_draft(
            session,
            project_id=state["project_id"],
            run_id=state["run_id"],
            channel="x",
            topic=state["chosen_topic"],
            content=content,
            hypothesis_tag=state.get("chosen_hypothesis"),
            utm_link_id=link.id,
        )
        out_ids.append(draft_id)
    return out_ids


async def enqueue_node(
    state: MarketerState,
    *,
    db_session: AsyncSession | None = None,
    target_url: str = "https://example.com",
) -> dict:
    if db_session is not None:
        ids = await _do_enqueue(state, db_session, target_url)
    else:
        async with _get_factory()() as s:
            ids = await _do_enqueue(state, s, target_url)
    return {"enqueued_draft_ids": ids}
```

- [ ] **Step 4: Run tests to verify pass**

Run: `uv run pytest tests/integration/test_enqueue_node.py -v`
Expected: 1 passed.

- [ ] **Step 5: Commit**

```bash
git add apps/worker/nodes/enqueue.py tests/integration/test_enqueue_node.py
git commit -m "feat: enqueue node creates UTM and pending draft"
```

---

## Task 16: Worker — full `marketer` graph and `agent_runs` lifecycle

**Files:**
- Create: `apps/worker/graphs/marketer.py`
- Test: `tests/integration/test_marketer_graph_full_run.py`

Wires nodes together and manages `agent_runs` row creation/closing. For Plan 1 we use LangGraph but without checkpointer — full re-run on restart is acceptable for an MVP.

- [ ] **Step 1: Write the failing test**

```python
# tests/integration/test_marketer_graph_full_run.py
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import pytest
from sqlalchemy import select

from apps.worker.graphs.marketer import run_marketer_for_project
from shared.db.models import AgentRun, Draft, Project


@pytest.fixture
async def project(session, tmp_path: Path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    from shared.config import get_settings
    get_settings.cache_clear()

    md = tmp_path / "projects" / "kbtu-bot" / "marketer.md"
    md.parent.mkdir(parents=True)
    md.write_text(
        "# Marketer Memory: kbtu-bot\n\n"
        "## Brand & Voice\n- Tone: casual\n\n"
        "## Content Strategy\n- Pillars: AI tutoring\n"
    )

    p = Project(slug="kbtu-bot", display_name="K", status="active", channels_active=["x"])
    session.add(p); await session.commit()
    return p


async def test_full_graph_run_creates_agent_run_and_draft(session, project):
    fake_search_results = [{"url": "https://a", "title": "x", "content": "y"}]
    fake_strategize = type("M", (), {"content": '{"topic": "T", "hypothesis": "tone:casual"}'})()
    fake_draft = type("M", (), {"content": "short tweet body"})()

    with (
        patch("apps.worker.nodes.research.SearchService.search_dedup",
              AsyncMock(return_value=fake_search_results)),
        patch("apps.worker.nodes.strategize._invoke_llm",
              AsyncMock(return_value=fake_strategize)),
        patch("apps.worker.nodes.draft_x._invoke_llm",
              AsyncMock(return_value=fake_draft)),
    ):
        run_id = await run_marketer_for_project(
            project_slug="kbtu-bot", target_url="https://kbtu.bot",
        )

    runs = (await session.execute(select(AgentRun))).scalars().all()
    assert len(runs) == 1
    assert runs[0].id == run_id
    assert runs[0].status == "success"
    assert runs[0].finished_at is not None

    drafts = (await session.execute(select(Draft))).scalars().all()
    assert len(drafts) == 1
    assert drafts[0].channel == "x"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/integration/test_marketer_graph_full_run.py -v`
Expected: FAIL — `ModuleNotFoundError`.

- [ ] **Step 3: Write `apps/worker/graphs/marketer.py`**

```python
from datetime import datetime, timezone
from uuid import UUID, uuid4

from langgraph.graph import END, START, StateGraph
from sqlalchemy import select

from apps.worker.nodes.draft_x import draft_x_node
from apps.worker.nodes.enqueue import enqueue_node
from apps.worker.nodes.load_context import load_context_node
from apps.worker.nodes.research import research_node
from apps.worker.nodes.strategize import strategize_node
from apps.worker.state import MarketerState
from shared.db.models import AgentRun, Project
from shared.db.session import _get_factory


def _build_graph():
    g = StateGraph(MarketerState)
    g.add_node("load_context", load_context_node)
    g.add_node("research", research_node)
    g.add_node("strategize", strategize_node)
    g.add_node("draft_x", draft_x_node)
    g.add_node("enqueue", enqueue_node)
    g.add_edge(START, "load_context")
    g.add_edge("load_context", "research")
    g.add_edge("research", "strategize")
    g.add_edge("strategize", "draft_x")
    g.add_edge("draft_x", "enqueue")
    g.add_edge("enqueue", END)
    return g.compile()


_graph = _build_graph()


async def run_marketer_for_project(*, project_slug: str, target_url: str) -> UUID:
    """Run one cron-tick of the marketer graph. Returns agent_run id."""
    async with _get_factory()() as session:
        proj = (await session.execute(
            select(Project).where(Project.slug == project_slug)
        )).scalar_one()

        run = AgentRun(
            id=uuid4(),
            project_id=proj.id,
            agent_type="marketer",
            trigger="cron",
            status="running",
            started_at=datetime.now(timezone.utc),
        )
        session.add(run)
        await session.commit()

    initial: MarketerState = {
        "project_id": proj.id,
        "project_slug": project_slug,
        "run_id": run.id,
        "ceo_inputs": [],
    }

    error_msg: str | None = None
    try:
        await _graph.ainvoke(
            initial,
            config={"configurable": {"thread_id": str(run.id)}},
        )
        status = "success"
    except Exception as e:
        status = "failed"
        error_msg = str(e)

    async with _get_factory()() as session:
        r = await session.get(AgentRun, run.id)
        r.status = status
        r.error = error_msg
        r.finished_at = datetime.now(timezone.utc)
        await session.commit()

    return run.id
```

- [ ] **Step 4: Run test to verify pass**

Run: `uv run pytest tests/integration/test_marketer_graph_full_run.py -v`
Expected: 1 passed.

- [ ] **Step 5: Commit**

```bash
git add apps/worker/graphs/marketer.py tests/integration/test_marketer_graph_full_run.py
git commit -m "feat: marketer LangGraph with agent_runs lifecycle"
```

---

## Task 17: Worker — `publish_x` node and publish sub-graph

**Files:**
- Create: `apps/worker/nodes/publish_x.py`
- Create: `apps/worker/graphs/publish.py`
- Test: `tests/integration/test_publish_subgraph.py`

Triggered post-approve. Loads draft, calls publisher-x MCP, marks published.

- [ ] **Step 1: Write the failing test**

```python
# tests/integration/test_publish_subgraph.py
from datetime import datetime, timezone
from unittest.mock import patch
from uuid import uuid4

import pytest
from sqlalchemy import select

from apps.worker.graphs.publish import publish_approved_draft
from shared.db.models import AgentRun, Draft, Project


@pytest.fixture
async def approved_draft(session):
    p = Project(slug="kbtu-bot", display_name="K", status="active", channels_active=["x"])
    session.add(p); await session.flush()
    r = AgentRun(project_id=p.id, agent_type="marketer", trigger="manual",
                 status="success", started_at=datetime.now(timezone.utc))
    session.add(r); await session.flush()
    d = Draft(
        project_id=p.id, run_id=r.id, channel="x",
        status="approved", topic="t", content={"body": "hello"},
    )
    session.add(d); await session.commit()
    return d


async def test_publish_x_marks_draft_published(session, approved_draft):
    class FakeXPub:
        def post_tweet(self, text):
            return {"ok": True, "external_id": "tweet-9999"}

    with patch("apps.worker.nodes.publish_x.XPublisher", return_value=FakeXPub()):
        await publish_approved_draft(approved_draft.id)

    d = (await session.execute(
        select(Draft).where(Draft.id == approved_draft.id)
    )).scalar_one()
    assert d.status == "published"
    assert d.external_id == "tweet-9999"


async def test_publish_x_marks_failed_on_error(session, approved_draft):
    class BoomPub:
        def post_tweet(self, text):
            from mcp_servers.publisher_x.server import PublishError
            raise PublishError("rate limited")

    with patch("apps.worker.nodes.publish_x.XPublisher", return_value=BoomPub()):
        with pytest.raises(Exception):
            await publish_approved_draft(approved_draft.id)

    d = (await session.execute(
        select(Draft).where(Draft.id == approved_draft.id)
    )).scalar_one()
    assert d.status == "failed"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/integration/test_publish_subgraph.py -v`
Expected: FAIL — `ModuleNotFoundError`.

- [ ] **Step 3: Write `apps/worker/nodes/publish_x.py`**

```python
from uuid import UUID

import tweepy
from sqlalchemy.ext.asyncio import AsyncSession

from apps.worker.mcp_client import XPublisher, mark_published
from shared.config import get_settings
from shared.db.models import Draft


def _make_client():
    s = get_settings()
    return tweepy.Client(
        consumer_key=s.x_api_key, consumer_secret=s.x_api_secret,
        access_token=s.x_access_token, access_token_secret=s.x_access_token_secret,
    )


async def publish_x_node(session: AsyncSession, draft: Draft) -> str:
    """Post the draft to X and mark it published. Returns external_id."""
    pub = XPublisher(client=_make_client())
    body = (draft.edited_content or draft.content)["body"]
    result = pub.post_tweet(body)
    if not result.get("ok"):
        raise RuntimeError(result.get("message", "publish failed"))
    external_id = result["external_id"]
    await mark_published(session, draft.id, external_id=external_id)
    return external_id
```

- [ ] **Step 4: Write `apps/worker/graphs/publish.py`**

```python
from uuid import UUID

from sqlalchemy import select

from apps.worker.nodes.publish_x import publish_x_node
from shared.db.models import Draft
from shared.db.session import _get_factory


async def publish_approved_draft(draft_id: UUID) -> str:
    """Pull approved draft and publish to its channel. Plan 1: only X."""
    async with _get_factory()() as session:
        d = (await session.execute(
            select(Draft).where(Draft.id == draft_id)
        )).scalar_one()
        if d.status != "approved":
            raise ValueError(f"draft {draft_id} is not approved (status={d.status})")
        if d.channel != "x":
            raise ValueError(f"channel {d.channel} not supported in Plan 1")
        try:
            return await publish_x_node(session, d)
        except Exception:
            d.status = "failed"
            await session.commit()
            raise
```

- [ ] **Step 5: Run tests to verify pass**

Run: `uv run pytest tests/integration/test_publish_subgraph.py -v`
Expected: 2 passed.

- [ ] **Step 6: Commit**

```bash
git add apps/worker/nodes/publish_x.py apps/worker/graphs/publish.py tests/integration/test_publish_subgraph.py
git commit -m "feat: publish_x node and publish-approved sub-graph"
```

---

## Task 18: Worker — APScheduler entrypoint

**Files:**
- Create: `apps/worker/main.py`

- [ ] **Step 1: Write `apps/worker/main.py`**

```python
import asyncio
import sys

import structlog
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from apps.worker.graphs.marketer import run_marketer_for_project
from shared.config import get_settings


log = structlog.get_logger()


async def _tick():
    s = get_settings()
    log.info("marketer.tick.start", slug=s.active_project_slug)
    try:
        run_id = await run_marketer_for_project(
            project_slug=s.active_project_slug,
            target_url=f"https://{s.active_project_slug}.example.com",
        )
        log.info("marketer.tick.done", run_id=str(run_id))
    except Exception as e:
        log.exception("marketer.tick.failed", error=str(e))


async def main():
    s = get_settings()
    scheduler = AsyncIOScheduler()
    minute, hour, day, month, dow = s.marketer_cron.split()
    scheduler.add_job(
        _tick,
        CronTrigger(minute=minute, hour=hour, day=day, month=month, day_of_week=dow),
        id="marketer-cron",
    )
    scheduler.start()
    log.info("worker.started", cron=s.marketer_cron)

    if "--once" in sys.argv:
        await _tick()
        return

    while True:
        await asyncio.sleep(3600)


if __name__ == "__main__":
    asyncio.run(main())
```

- [ ] **Step 2: Run a one-shot tick locally to verify (skip test, manual smoke)**

Run: `uv run python -m apps.worker.main --once`
Expected: After bootstrap_kbtu_project script (Task 23) runs, a marketer run executes end-to-end without crashing. For now, just verify the import:

Run: `uv run python -c "from apps.worker.main import main; print('ok')"`
Expected: `ok`.

- [ ] **Step 3: Commit**

```bash
git add apps/worker/main.py
git commit -m "feat: worker APScheduler entrypoint with --once mode"
```

---

## Task 19: Dashboard backend — FastAPI app skeleton + bearer auth

**Files:**
- Create: `apps/dashboard/__init__.py`
- Create: `apps/dashboard/api/__init__.py`
- Create: `apps/dashboard/api/main.py`
- Create: `apps/dashboard/api/auth.py`
- Test: `tests/integration/test_dashboard_auth.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/integration/test_dashboard_auth.py
import os

import pytest
from httpx import ASGITransport, AsyncClient


@pytest.fixture
async def client(monkeypatch):
    monkeypatch.setenv("DASHBOARD_AUTH_TOKEN", "secret123")
    from shared.config import get_settings
    get_settings.cache_clear()
    from apps.dashboard.api.main import app
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


async def test_health_is_public(client):
    r = await client.get("/health")
    assert r.status_code == 200


async def test_drafts_endpoint_rejects_no_token(client):
    r = await client.get("/api/projects/kbtu-bot/drafts")
    assert r.status_code == 401


async def test_drafts_endpoint_rejects_wrong_token(client):
    r = await client.get(
        "/api/projects/kbtu-bot/drafts",
        headers={"Authorization": "Bearer wrong"},
    )
    assert r.status_code == 401


async def test_drafts_endpoint_accepts_correct_token(client):
    r = await client.get(
        "/api/projects/kbtu-bot/drafts",
        headers={"Authorization": "Bearer secret123"},
    )
    # 404 is OK — project may not exist; the point is auth passed
    assert r.status_code in (200, 404)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/integration/test_dashboard_auth.py -v`
Expected: FAIL — `ModuleNotFoundError`.

- [ ] **Step 3: Write `apps/dashboard/__init__.py`** and `apps/dashboard/api/__init__.py` (both empty)

```python
```

- [ ] **Step 4: Write `apps/dashboard/api/auth.py`**

```python
from fastapi import Header, HTTPException, status

from shared.config import get_settings


async def require_bearer(authorization: str | None = Header(default=None)) -> None:
    if authorization is None or not authorization.startswith("Bearer "):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "missing bearer token")
    token = authorization.removeprefix("Bearer ").strip()
    if token != get_settings().dashboard_auth_token:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid token")
```

- [ ] **Step 5: Write `apps/dashboard/api/main.py`**

```python
from fastapi import Depends, FastAPI

from apps.dashboard.api.auth import require_bearer

app = FastAPI(title="Solo-Business Dashboard API")


@app.get("/health")
async def health() -> dict:
    return {"ok": True}


@app.get("/api/projects/{slug}/drafts", dependencies=[Depends(require_bearer)])
async def list_drafts(slug: str) -> dict:
    # Filled in by Task 20
    return {"drafts": [], "slug": slug}
```

- [ ] **Step 6: Run tests to verify pass**

Run: `uv run pytest tests/integration/test_dashboard_auth.py -v`
Expected: 4 passed.

- [ ] **Step 7: Commit**

```bash
git add apps/dashboard/ tests/integration/test_dashboard_auth.py
git commit -m "feat: dashboard FastAPI skeleton + bearer auth"
```

---

## Task 20: Dashboard backend — list pending drafts endpoint

**Files:**
- Create: `apps/dashboard/api/drafts.py`
- Modify: `apps/dashboard/api/main.py`
- Test: `tests/integration/test_drafts_endpoint.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/integration/test_drafts_endpoint.py
from datetime import datetime, timezone
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker

from shared.db.models import AgentRun, Draft, Project


@pytest.fixture
async def client(engine, monkeypatch):
    monkeypatch.setenv("DASHBOARD_AUTH_TOKEN", "secret")
    from shared.config import get_settings
    get_settings.cache_clear()
    from apps.dashboard.api.main import app
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


@pytest.fixture
async def seed(session):
    p = Project(slug="kbtu-bot", display_name="K", status="active", channels_active=["x"])
    session.add(p); await session.flush()
    r = AgentRun(project_id=p.id, agent_type="marketer", trigger="cron",
                 status="success", started_at=datetime.now(timezone.utc))
    session.add(r); await session.flush()
    d1 = Draft(project_id=p.id, run_id=r.id, channel="x", status="pending",
               topic="t1", content={"body": "first"})
    d2 = Draft(project_id=p.id, run_id=r.id, channel="x", status="approved",
               topic="t2", content={"body": "second"})
    session.add_all([d1, d2])
    await session.commit()
    return p


async def test_list_drafts_returns_only_pending(client, seed):
    r = await client.get(
        "/api/projects/kbtu-bot/drafts",
        headers={"Authorization": "Bearer secret"},
    )
    assert r.status_code == 200
    data = r.json()
    assert len(data["drafts"]) == 1
    assert data["drafts"][0]["topic"] == "t1"


async def test_list_drafts_unknown_project_returns_404(client):
    r = await client.get(
        "/api/projects/no-such-project/drafts",
        headers={"Authorization": "Bearer secret"},
    )
    assert r.status_code == 404
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/integration/test_drafts_endpoint.py -v`
Expected: FAIL — current endpoint returns empty list, no DB lookup.

- [ ] **Step 3: Write `apps/dashboard/api/drafts.py`**

```python
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.dashboard.api.auth import require_bearer
from apps.worker.mcp_client import approve, list_pending, reject
from shared.db.models import Project
from shared.db.session import _get_factory


router = APIRouter(prefix="/api/projects/{slug}", dependencies=[Depends(require_bearer)])


async def _get_project(session: AsyncSession, slug: str) -> Project:
    proj = (await session.execute(select(Project).where(Project.slug == slug))).scalar_one_or_none()
    if proj is None:
        raise HTTPException(404, f"project {slug!r} not found")
    return proj


@router.get("/drafts")
async def list_drafts(slug: str) -> dict:
    async with _get_factory()() as session:
        proj = await _get_project(session, slug)
        rows = await list_pending(session, proj.id)
        return {
            "drafts": [
                {
                    "id": str(d.id),
                    "channel": d.channel,
                    "topic": d.topic,
                    "content": d.content,
                    "hypothesis_tag": d.hypothesis_tag,
                    "created_at": d.created_at.isoformat() if d.created_at else None,
                }
                for d in rows
            ]
        }
```

- [ ] **Step 4: Modify `apps/dashboard/api/main.py` to use the router**

```python
from fastapi import FastAPI

from apps.dashboard.api.drafts import router as drafts_router

app = FastAPI(title="Solo-Business Dashboard API")


@app.get("/health")
async def health() -> dict:
    return {"ok": True}


app.include_router(drafts_router)
```

- [ ] **Step 5: Run tests to verify pass**

Run: `uv run pytest tests/integration/test_drafts_endpoint.py -v`
Expected: 2 passed.

- [ ] **Step 6: Commit**

```bash
git add apps/dashboard/api/drafts.py apps/dashboard/api/main.py tests/integration/test_drafts_endpoint.py
git commit -m "feat: list pending drafts endpoint"
```

---

## Task 21: Dashboard backend — approve and reject endpoints

**Files:**
- Modify: `apps/dashboard/api/drafts.py`
- Test: `tests/integration/test_approve_reject_endpoints.py`

Approve triggers publish in background; reject writes Decisions Log.

- [ ] **Step 1: Write the failing test**

```python
# tests/integration/test_approve_reject_endpoints.py
import asyncio
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

from shared.db.models import AgentRun, Draft, Project


@pytest.fixture
async def client(engine, monkeypatch, tmp_path: Path):
    monkeypatch.setenv("DASHBOARD_AUTH_TOKEN", "s")
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    from shared.config import get_settings
    get_settings.cache_clear()
    from apps.dashboard.api.main import app
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


@pytest.fixture
async def pending_draft(session):
    p = Project(slug="kbtu-bot", display_name="K", status="active", channels_active=["x"])
    session.add(p); await session.flush()
    r = AgentRun(project_id=p.id, agent_type="marketer", trigger="cron",
                 status="success", started_at=datetime.now(timezone.utc))
    session.add(r); await session.flush()
    d = Draft(project_id=p.id, run_id=r.id, channel="x", status="pending",
              topic="t", content={"body": "hello"})
    session.add(d); await session.commit()
    return d


async def test_approve_marks_approved_and_schedules_publish(client, pending_draft, monkeypatch):
    fake_publish = AsyncMock(return_value="tweet-1")
    with patch("apps.dashboard.api.drafts.publish_approved_draft", fake_publish):
        r = await client.post(
            f"/api/projects/kbtu-bot/drafts/{pending_draft.id}/approve",
            headers={"Authorization": "Bearer s"},
            json={},
        )
    assert r.status_code == 200
    # Background task gets a chance
    await asyncio.sleep(0.05)
    fake_publish.assert_awaited_once()


async def test_approve_with_edits_stores_edited_content(client, pending_draft, session):
    with patch("apps.dashboard.api.drafts.publish_approved_draft", AsyncMock(return_value="t")):
        r = await client.post(
            f"/api/projects/kbtu-bot/drafts/{pending_draft.id}/approve",
            headers={"Authorization": "Bearer s"},
            json={"edited_content": {"body": "edited body"}},
        )
    assert r.status_code == 200

    fresh = (await session.execute(select(Draft).where(Draft.id == pending_draft.id))).scalar_one()
    assert fresh.edited_content == {"body": "edited body"}


async def test_reject_writes_decisions_log(client, pending_draft, tmp_path: Path):
    md = tmp_path / "projects" / "kbtu-bot" / "marketer.md"
    md.parent.mkdir(parents=True)
    md.write_text("# Marketer Memory: kbtu-bot\n\n## Decisions Log\n")

    r = await client.post(
        f"/api/projects/kbtu-bot/drafts/{pending_draft.id}/reject",
        headers={"Authorization": "Bearer s"},
        json={"reason": "too formal"},
    )
    assert r.status_code == 200

    text = md.read_text()
    assert "REJECT" in text
    assert "too formal" in text
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/integration/test_approve_reject_endpoints.py -v`
Expected: FAIL — endpoints not defined.

- [ ] **Step 3: Modify `apps/dashboard/api/drafts.py` — add approve/reject**

```python
from datetime import date
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.dashboard.api.auth import require_bearer
from apps.worker.graphs.publish import publish_approved_draft
from apps.worker.mcp_client import MemoryStore, approve as approve_db, list_pending, reject as reject_db
from shared.config import get_settings
from shared.db.models import Draft, Project
from shared.db.session import _get_factory


router = APIRouter(prefix="/api/projects/{slug}", dependencies=[Depends(require_bearer)])


class ApproveBody(BaseModel):
    edited_content: dict | None = None


class RejectBody(BaseModel):
    reason: str


async def _get_project(session: AsyncSession, slug: str) -> Project:
    proj = (await session.execute(
        select(Project).where(Project.slug == slug)
    )).scalar_one_or_none()
    if proj is None:
        raise HTTPException(404, f"project {slug!r} not found")
    return proj


@router.get("/drafts")
async def list_drafts(slug: str) -> dict:
    async with _get_factory()() as session:
        proj = await _get_project(session, slug)
        rows = await list_pending(session, proj.id)
        return {
            "drafts": [
                {
                    "id": str(d.id),
                    "channel": d.channel,
                    "topic": d.topic,
                    "content": d.content,
                    "hypothesis_tag": d.hypothesis_tag,
                    "created_at": d.created_at.isoformat() if d.created_at else None,
                }
                for d in rows
            ]
        }


@router.post("/drafts/{draft_id}/approve")
async def approve_draft(
    slug: str, draft_id: UUID, body: ApproveBody, bg: BackgroundTasks,
) -> dict:
    async with _get_factory()() as session:
        await _get_project(session, slug)
        await approve_db(session, draft_id, edited_content=body.edited_content)
    # Schedule publish in background (Plan 1: in-process)
    bg.add_task(publish_approved_draft, draft_id)
    return {"ok": True, "draft_id": str(draft_id)}


@router.post("/drafts/{draft_id}/reject")
async def reject_draft(slug: str, draft_id: UUID, body: RejectBody) -> dict:
    async with _get_factory()() as session:
        await _get_project(session, slug)
        await reject_db(session, draft_id, reason=body.reason)
        d = await session.get(Draft, draft_id)
        topic = d.topic if d else "(unknown)"

    store = MemoryStore(data_dir=get_settings().data_dir)
    line = f"- {date.today().isoformat()} REJECT [{slug}]: {topic}: {body.reason}"
    store.append_section(slug, "marketer", "Decisions Log", line)
    return {"ok": True, "draft_id": str(draft_id)}
```

- [ ] **Step 4: Run tests to verify pass**

Run: `uv run pytest tests/integration/test_approve_reject_endpoints.py -v`
Expected: 3 passed.

- [ ] **Step 5: Commit**

```bash
git add apps/dashboard/api/drafts.py tests/integration/test_approve_reject_endpoints.py
git commit -m "feat: approve/reject endpoints with publish trigger and decisions log"
```

---

## Task 22: Dashboard backend — `/r/<code>` redirect handler

**Files:**
- Create: `apps/dashboard/api/shortener.py`
- Modify: `apps/dashboard/api/main.py`
- Test: `tests/integration/test_shortener_endpoint.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/integration/test_shortener_endpoint.py
import hashlib
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

from shared.db.models import Click, Project, UtmLink


@pytest.fixture
async def client(engine, monkeypatch):
    monkeypatch.setenv("DASHBOARD_AUTH_TOKEN", "s")
    from shared.config import get_settings
    get_settings.cache_clear()
    from apps.dashboard.api.main import app
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


@pytest.fixture
async def link(session):
    p = Project(slug="kbtu-bot", display_name="K", status="active", channels_active=["x"])
    session.add(p); await session.flush()
    l = UtmLink(project_id=p.id, short_code="abc123",
                target_url="https://kbtu.bot/?utm_source=x")
    session.add(l); await session.commit()
    return l


async def test_redirect_returns_302_and_logs_click(client, link, session):
    r = await client.get(f"/r/{link.short_code}", follow_redirects=False,
                         headers={"User-Agent": "test-agent"})
    assert r.status_code == 302
    assert r.headers["location"] == link.target_url

    rows = (await session.execute(select(Click).where(Click.utm_link_id == link.id))).scalars().all()
    assert len(rows) == 1
    assert rows[0].user_agent == "test-agent"


async def test_redirect_unknown_code_404(client):
    r = await client.get("/r/no-such")
    assert r.status_code == 404
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/integration/test_shortener_endpoint.py -v`
Expected: FAIL — endpoint not defined.

- [ ] **Step 3: Write `apps/dashboard/api/shortener.py`**

```python
import hashlib

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select

from shared.db.models import Click, UtmLink
from shared.db.session import _get_factory


router = APIRouter()


@router.get("/r/{code}")
async def redirect(code: str, request: Request) -> RedirectResponse:
    async with _get_factory()() as session:
        link = (await session.execute(
            select(UtmLink).where(UtmLink.short_code == code)
        )).scalar_one_or_none()
        if link is None:
            raise HTTPException(404, "unknown short code")

        ip = request.client.host if request.client else "?"
        ip_hash = hashlib.sha256(ip.encode()).hexdigest()[:32]

        session.add(Click(
            utm_link_id=link.id,
            ip_hash=ip_hash,
            user_agent=request.headers.get("user-agent"),
            referrer=request.headers.get("referer"),
        ))
        await session.commit()

        return RedirectResponse(url=link.target_url, status_code=302)
```

- [ ] **Step 4: Modify `apps/dashboard/api/main.py`**

```python
from fastapi import FastAPI

from apps.dashboard.api.drafts import router as drafts_router
from apps.dashboard.api.shortener import router as shortener_router

app = FastAPI(title="Solo-Business Dashboard API")


@app.get("/health")
async def health() -> dict:
    return {"ok": True}


app.include_router(drafts_router)
app.include_router(shortener_router)
```

- [ ] **Step 5: Run tests to verify pass**

Run: `uv run pytest tests/integration/test_shortener_endpoint.py -v`
Expected: 2 passed.

- [ ] **Step 6: Commit**

```bash
git add apps/dashboard/api/shortener.py apps/dashboard/api/main.py tests/integration/test_shortener_endpoint.py
git commit -m "feat: /r/<code> redirect with click logging"
```

---

## Task 23: Bootstrap script for `kbtu-bot` project

**Files:**
- Create: `scripts/bootstrap_kbtu_project.py`
- Create: `scripts/__init__.py`

Idempotent: creates the Project DB row and seeds `marketer.md` if missing.

- [ ] **Step 1: Write `scripts/__init__.py`** (empty)

```python
```

- [ ] **Step 2: Write `scripts/bootstrap_kbtu_project.py`**

```python
"""Idempotent bootstrap for the Plan 1 single-tenant project.

Run: `uv run python -m scripts.bootstrap_kbtu_project`
"""
import asyncio

from sqlalchemy import select

from apps.worker.mcp_client import MemoryStore
from shared.config import get_settings
from shared.db.models import Project
from shared.db.session import _get_factory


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
```

- [ ] **Step 3: Run the bootstrap script**

Run: `uv run python -m scripts.bootstrap_kbtu_project`
Expected: prints `created project kbtu-bot` and `wrote initial ./data/projects/kbtu-bot/marketer.md`. Re-running prints `already exists` for both.

- [ ] **Step 4: Commit**

```bash
git add scripts/
git commit -m "feat: bootstrap script for kbtu-bot project + initial marketer.md"
```

---

## Task 24: Next.js dashboard scaffold + login + queue page

**Files:**
- Create: `apps/dashboard/web/package.json`
- Create: `apps/dashboard/web/next.config.js`
- Create: `apps/dashboard/web/tsconfig.json`
- Create: `apps/dashboard/web/tailwind.config.ts`
- Create: `apps/dashboard/web/postcss.config.js`
- Create: `apps/dashboard/web/components.json`
- Create: `apps/dashboard/web/app/globals.css`
- Create: `apps/dashboard/web/app/layout.tsx`
- Create: `apps/dashboard/web/app/login/page.tsx`
- Create: `apps/dashboard/web/app/projects/[slug]/queue/page.tsx`
- Create: `apps/dashboard/web/lib/api.ts`

For Plan 1: simple token-paste login (paste the bearer token, save in localStorage). Plan 4 swaps to magic-link.

- [ ] **Step 1: Bootstrap Next.js app**

Run from `apps/dashboard/web/`:
```bash
cd apps/dashboard/web
npx --yes create-next-app@15 . --ts --tailwind --eslint --app --no-src-dir --import-alias "@/*" --use-npm --turbopack --skip-install
npm install
npm install -D shadcn@latest
npx shadcn@latest init -y --base-color slate
npx shadcn@latest add button card textarea input label
```
Expected: `package.json`, `tailwind.config.ts`, `app/layout.tsx`, `app/page.tsx`, `components/ui/*` exist.

- [ ] **Step 2: Replace `apps/dashboard/web/lib/api.ts`**

```typescript
const API_BASE = process.env.NEXT_PUBLIC_API_BASE ?? 'http://localhost:8000';

function getToken(): string | null {
  if (typeof window === 'undefined') return null;
  return localStorage.getItem('dashboard_token');
}

async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getToken();
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(init.headers ?? {}),
    },
  });
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.json();
}

export interface Draft {
  id: string;
  channel: string;
  topic: string;
  content: { body: string };
  hypothesis_tag: string | null;
  created_at: string | null;
}

export const api = {
  setToken(token: string) {
    localStorage.setItem('dashboard_token', token);
  },
  hasToken(): boolean {
    return getToken() !== null;
  },
  listDrafts(slug: string) {
    return apiFetch<{ drafts: Draft[] }>(`/api/projects/${slug}/drafts`);
  },
  approve(slug: string, draftId: string, editedContent?: { body: string }) {
    return apiFetch<{ ok: boolean }>(
      `/api/projects/${slug}/drafts/${draftId}/approve`,
      { method: 'POST', body: JSON.stringify({ edited_content: editedContent }) }
    );
  },
  reject(slug: string, draftId: string, reason: string) {
    return apiFetch<{ ok: boolean }>(
      `/api/projects/${slug}/drafts/${draftId}/reject`,
      { method: 'POST', body: JSON.stringify({ reason }) }
    );
  },
};
```

- [ ] **Step 3: Replace `apps/dashboard/web/app/login/page.tsx`**

```tsx
'use client';
import { useState } from 'react';
import { useRouter } from 'next/navigation';

import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';

import { api } from '@/lib/api';

export default function LoginPage() {
  const [token, setToken] = useState('');
  const router = useRouter();

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    api.setToken(token);
    router.push('/projects/kbtu-bot/queue');
  }

  return (
    <main className="max-w-md mx-auto mt-20 p-6 space-y-4">
      <h1 className="text-2xl font-semibold">Solo-Business CEO Login</h1>
      <form onSubmit={handleSubmit} className="space-y-3">
        <div>
          <Label htmlFor="token">Dashboard token</Label>
          <Input id="token" type="password" value={token}
                 onChange={e => setToken(e.target.value)} />
        </div>
        <Button type="submit">Continue</Button>
      </form>
    </main>
  );
}
```

- [ ] **Step 4: Replace `apps/dashboard/web/app/projects/[slug]/queue/page.tsx`**

```tsx
'use client';
import { useEffect, useState } from 'react';
import { useParams, useRouter } from 'next/navigation';

import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import { Textarea } from '@/components/ui/textarea';

import { api, type Draft } from '@/lib/api';

export default function QueuePage() {
  const { slug } = useParams<{ slug: string }>();
  const router = useRouter();
  const [drafts, setDrafts] = useState<Draft[]>([]);
  const [loading, setLoading] = useState(true);
  const [edited, setEdited] = useState<Record<string, string>>({});

  useEffect(() => {
    if (!api.hasToken()) {
      router.push('/login');
      return;
    }
    refresh();
  }, [slug]);

  async function refresh() {
    setLoading(true);
    try {
      const r = await api.listDrafts(slug);
      setDrafts(r.drafts);
    } finally {
      setLoading(false);
    }
  }

  async function handleApprove(d: Draft) {
    const editedBody = edited[d.id];
    const editedContent =
      editedBody !== undefined && editedBody !== d.content.body
        ? { body: editedBody }
        : undefined;
    await api.approve(slug, d.id, editedContent);
    await refresh();
  }

  async function handleReject(d: Draft) {
    const reason = prompt('Why reject?', '') ?? '';
    if (!reason) return;
    await api.reject(slug, d.id, reason);
    await refresh();
  }

  if (loading) return <main className="p-6">Loading…</main>;

  return (
    <main className="max-w-3xl mx-auto p-6 space-y-4">
      <header className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold">{slug} — Pending drafts ({drafts.length})</h1>
        <Button variant="outline" onClick={refresh}>Refresh</Button>
      </header>

      {drafts.map(d => (
        <Card key={d.id} className="p-4 space-y-3">
          <div className="text-sm text-slate-500">
            {d.channel.toUpperCase()} · {d.topic}
            {d.hypothesis_tag && ` · ${d.hypothesis_tag}`}
          </div>
          <Textarea
            defaultValue={d.content.body}
            rows={4}
            onChange={e => setEdited(p => ({ ...p, [d.id]: e.target.value }))}
          />
          <div className="text-xs text-slate-400">
            {(edited[d.id] ?? d.content.body).length} chars
          </div>
          <div className="flex gap-2">
            <Button onClick={() => handleApprove(d)}>Approve & Publish</Button>
            <Button variant="destructive" onClick={() => handleReject(d)}>Reject</Button>
          </div>
        </Card>
      ))}

      {drafts.length === 0 && <p className="text-slate-500">No pending drafts.</p>}
    </main>
  );
}
```

- [ ] **Step 5: Replace `apps/dashboard/web/app/page.tsx`**

```tsx
import { redirect } from 'next/navigation';

export default function Home() {
  redirect('/login');
}
```

- [ ] **Step 6: Verify build**

Run: `cd apps/dashboard/web && npm run build`
Expected: build succeeds, no type errors.

- [ ] **Step 7: Commit**

```bash
git add apps/dashboard/web/
git commit -m "feat: Next.js dashboard with login + queue pages"
```

---

## Task 25: End-to-end smoke test

**Files:**
- Create: `scripts/e2e_smoke.py`

A single-command verification that the full pipeline works against a real Postgres + mocked X API.

- [ ] **Step 1: Write `scripts/e2e_smoke.py`**

```python
"""End-to-end smoke test for Plan 1 MVP.

Prereq:
- `docker compose up -d postgres` is running
- `uv run alembic upgrade head` was run
- `uv run python -m scripts.bootstrap_kbtu_project` was run
- ANTHROPIC_API_KEY and TAVILY_API_KEY are set (or mock them)

Run: `uv run python -m scripts.e2e_smoke`
"""
import asyncio
from datetime import datetime, timezone, timedelta
from unittest.mock import AsyncMock, patch

from sqlalchemy import select

from apps.worker.graphs.marketer import run_marketer_for_project
from apps.worker.graphs.publish import publish_approved_draft
from apps.worker.mcp_client import approve
from shared.db.models import AgentRun, Click, Draft, UtmLink
from shared.db.session import _get_factory


class _FakeClient:
    """Stand-in tweepy.Client that doesn't hit the network."""
    def create_tweet(self, text: str):
        return type("R", (), {"data": {"id": f"tweet-{datetime.now().timestamp()}"}})()


async def main():
    print("== 1. Run marketer cron-tick (mocked search + LLM + publisher) ==")
    fake_search = [{"url": "https://example.com/a", "title": "A", "content": "..."}]
    fake_strat = type("M", (), {"content": '{"topic":"smoke","hypothesis":"tone:casual"}'})()
    fake_draft = type("M", (), {"content": "smoke tweet body <link>"})()

    with (
        patch("apps.worker.nodes.research.SearchService.search_dedup",
              AsyncMock(return_value=fake_search)),
        patch("apps.worker.nodes.strategize._invoke_llm",
              AsyncMock(return_value=fake_strat)),
        patch("apps.worker.nodes.draft_x._invoke_llm",
              AsyncMock(return_value=fake_draft)),
    ):
        run_id = await run_marketer_for_project(
            project_slug="kbtu-bot", target_url="https://kbtu.bot",
        )
    print(f"   run_id={run_id}")

    print("== 2. Verify draft is pending ==")
    async with _get_factory()() as s:
        rows = (await s.execute(select(Draft).where(Draft.run_id == run_id))).scalars().all()
        assert len(rows) == 1, f"expected 1 draft, got {len(rows)}"
        draft = rows[0]
        assert draft.status == "pending"
        print(f"   draft_id={draft.id} body={draft.content['body']!r}")

    print("== 3. Approve the draft ==")
    async with _get_factory()() as s:
        await approve(s, draft.id, edited_content=None)

    print("== 4. Publish (mocked X client) ==")
    with patch("apps.worker.nodes.publish_x._make_client", return_value=_FakeClient()):
        external_id = await publish_approved_draft(draft.id)
    print(f"   external_id={external_id}")

    print("== 5. Simulate a click ==")
    async with _get_factory()() as s:
        link = (await s.execute(
            select(UtmLink).where(UtmLink.draft_id == draft.id)
        )).scalar_one()
        s.add(Click(utm_link_id=link.id, ip_hash="test", user_agent="smoke"))
        await s.commit()

    print("== 6. Verify final state ==")
    async with _get_factory()() as s:
        d = (await s.execute(select(Draft).where(Draft.id == draft.id))).scalar_one()
        assert d.status == "published"
        assert d.external_id == external_id
        run = await s.get(AgentRun, run_id)
        assert run.status == "success"
        click = (await s.execute(select(Click))).scalars().first()
        assert click is not None
    print("\nALL CHECKS PASSED ✓")


if __name__ == "__main__":
    asyncio.run(main())
```

- [ ] **Step 2: Ensure prereqs and run**

Run, in order:
```bash
docker compose up -d postgres
uv run alembic upgrade head
uv run python -m scripts.bootstrap_kbtu_project
uv run python -m scripts.e2e_smoke
```
Expected: prints `ALL CHECKS PASSED ✓`.

- [ ] **Step 3: Commit**

```bash
git add scripts/e2e_smoke.py
git commit -m "feat: e2e smoke test verifying full Plan 1 pipeline"
```

---

## Task 26: README and runbook

**Files:**
- Modify: `README.md`

- [ ] **Step 1: Replace `README.md`**

```markdown
# Solo-Business — Plan 1 (MVP Vertical Slice)

End-to-end skeleton: cron-tick → research → X draft → CEO approves in dashboard → publish to X → UTM clicks logged.

## Architecture (Plan 1 scope)

- **MCP servers**: `memory-markdown`, `queue-postgres`, `search-tavily`, `shortener-utm`, `publisher-x`
- **Worker**: APScheduler + LangGraph marketer graph (3×/week cron)
- **Dashboard**: FastAPI + Next.js queue page
- **Storage**: Postgres (Railway) + markdown memory in `./data/projects/<slug>/`

Deferred to later plans: Telegram bot, LinkedIn/Email channels, onboarding wizard, multi-tenant UI, analytics, daily digest.

## Local dev

```bash
# 1. Start Postgres
docker compose up -d postgres

# 2. Install deps
uv sync

# 3. Configure env
cp .env.example .env
# Edit .env — set ANTHROPIC_API_KEY, TAVILY_API_KEY, X_*, DASHBOARD_AUTH_TOKEN

# 4. Migrate DB
uv run alembic upgrade head

# 5. Bootstrap kbtu-bot project
uv run python -m scripts.bootstrap_kbtu_project

# 6. Run smoke test
uv run python -m scripts.e2e_smoke

# 7. Run dashboard backend
uv run uvicorn apps.dashboard.api.main:app --reload --port 8000

# 8. Run dashboard frontend
cd apps/dashboard/web && npm run dev
# open http://localhost:3000

# 9. Run worker (cron mode)
uv run python -m apps.worker.main

# Or run a single cron-tick now
uv run python -m apps.worker.main --once
```

## Tests

```bash
uv run pytest                    # all
uv run pytest tests/unit -v      # unit only
uv run pytest tests/integration  # integration
```

## Deploy (Railway)

Plan 1 deployment is a stretch goal — MVP correctness comes first. Deployment instructions live in Plan 6.
```

- [ ] **Step 2: Commit**

```bash
git add README.md
git commit -m "docs: README runbook for Plan 1"
```

---

## Self-Review

Coverage against spec sections:

- ✅ Section 1 (Goals): MVP focused on marketer + X only — explicit in plan goal/scope
- ✅ Section 2 (Architecture): MCP-first realized via 5 servers + worker + dashboard
- ✅ Section 3 (LangGraph): Tasks 11–17 build all marketer nodes + publish sub-graph
- ✅ Section 4 (Memory): Task 5 builds H2-section MemoryStore; Task 23 seeds initial `marketer.md`
- ✅ Section 5 (Deployment topology): Plan 1 stays local; Railway deferred to Plan 6 explicitly
- ✅ Section 6 (Data model): Task 3 creates all 7 tables in one migration
- ⚠️ Section 7 (Onboarding): Deferred to Plan 4, called out in plan scope
- ✅ Section 8 (MCP servers): Tasks 5–9 build the 5 needed for Plan 1
- ✅ Section 9 (Dashboard): Tasks 19–22 backend, Task 24 frontend
- ⚠️ Section 10 (Error handling): Plan 1 handles publish failures (Task 17/21) and missing tokens; full alert/observability deferred to Plan 6
- ✅ Section 11 (Testing): Unit tests in every server task, integration tests for graph + endpoints, e2e smoke in Task 25
- ⚠️ Section 13 (Repo layout): Plan 1 uses the layout from spec section 13

Placeholder scan: no TBD/TODO. All steps include concrete code and exact commands.

Type consistency check:
- `MarketerState` keys (`project_id`, `project_slug`, `run_id`, `memory_full`, `ceo_inputs`, `research`, `chosen_topic`, `chosen_hypothesis`, `draft_x`, `enqueued_draft_ids`) — used identically in tasks 11, 12, 13, 14, 15, 16
- `XContent.body` — used in task 14 and 17 consistently
- `Draft.status` enum: `'pending' | 'approved' | 'rejected' | 'published' | 'failed'` — used identically across queue MCP, dashboard endpoints, publish sub-graph
- `MemoryStore.read_section / write_section / append_section / read_full` — used in tasks 11, 21, 23 consistently
- `enqueue_draft / approve / reject / mark_published / list_pending` signatures — used identically across worker nodes and dashboard endpoints

No issues found.

---

## Execution Handoff

Plan complete and saved to `docs/superpowers/plans/2026-04-25-mvp-vertical-slice.md`. Two execution options:

**1. Subagent-Driven (recommended)** — I dispatch a fresh subagent per task, review between tasks, fast iteration.

**2. Inline Execution** — Execute tasks in this session using executing-plans, batch execution with checkpoints.

Which approach?
