# Email/Password Auth Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace static `DASHBOARD_AUTH_TOKEN` with real email/password registration and login using JWT in HttpOnly cookies, with per-user project isolation.

**Architecture:** A new `User` model owns `Project` rows via `owner_id`. FastAPI issues a signed JWT in an HttpOnly cookie on register/login; a `require_user` dependency decodes it on every protected request. All project queries are filtered by `owner_id = current_user.id`. Frontend drops `localStorage` token handling and uses `credentials: 'include'`.

**Tech Stack:** `python-jose[cryptography]` (JWT), `passlib[bcrypt]` (password hashing), FastAPI cookie responses, Next.js 15 App Router, httpx cookie jar in tests.

---

## File Map

| Action | Path |
|--------|------|
| Modify | `pyproject.toml` — add python-jose, passlib |
| Modify | `apps/shared/db/models.py` — add `User`, add `owner_id` to `Project` |
| Delete | `alembic/versions/2897ce7f930f_initial_schema.py` |
| Delete | `alembic/versions/3aee245d1742_add_use_alter_fk_utm_links_draft_id.py` |
| Delete | `alembic/versions/9bc983f32b8e_add_fk_utm_links_draft_id_constraint.py` |
| Delete | `alembic/versions/f422dae2e553_add_target_url_to_projects.py` |
| Delete | `alembic/versions/fd4ad8aaff70_convert_datetime_columns_to_timestamptz.py` |
| Create | `alembic/versions/001_initial.py` — single fresh migration |
| Modify | `apps/shared/config.py` — remove `dashboard_auth_token`, add `secret_key` |
| Modify | `apps/dashboard/api/auth.py` — replace `require_bearer` with `require_user` + JWT helpers |
| Create | `apps/dashboard/api/auth_router.py` — register/login/logout/me |
| Modify | `apps/dashboard/api/main.py` — include `auth_router` |
| Modify | `apps/dashboard/api/projects.py` — use `require_user`, filter by `owner_id` |
| Modify | `apps/dashboard/api/drafts.py` — use `require_user`, pass `user_id` to `_get_project` |
| Modify | `apps/dashboard/api/analytics_router.py` — use `require_user` |
| Modify | `apps/dashboard/api/runs.py` — use `require_user` |
| Modify | `apps/dashboard/api/memory.py` — use `require_user`, verify project ownership |
| Modify | `apps/dashboard/api/onboarding.py` — use `require_user`, verify project ownership |
| Modify | `tests/conftest.py` — add `authed_client` fixture |
| Rewrite | `tests/integration/test_dashboard_auth.py` |
| Modify | `tests/integration/test_drafts_endpoint.py` |
| Modify | `tests/integration/test_approve_reject_endpoints.py` |
| Modify | `tests/integration/test_projects_endpoint.py` |
| Modify | `tests/integration/test_analytics_runs_endpoint.py` |
| Modify | `tests/integration/test_memory_endpoint.py` |
| Modify | `tests/integration/test_onboarding_endpoint.py` |
| Modify | `tests/integration/test_shortener_endpoint.py` |
| Rewrite | `apps/dashboard/web/app/login/page.tsx` |
| Create | `apps/dashboard/web/app/register/page.tsx` |
| Modify | `apps/dashboard/web/lib/api.ts` |
| Modify | `apps/dashboard/web/app/(dashboard)/layout.tsx` |
| Modify | `.env.example` |

---

## Task 1: Add Python dependencies

**Files:**
- Modify: `pyproject.toml`

- [ ] **Step 1: Add python-jose and passlib to pyproject.toml**

In the `dependencies` list, add:
```toml
  "python-jose[cryptography]>=3.3.0",
  "passlib[bcrypt]>=1.7.4",
```

- [ ] **Step 2: Install**

```bash
uv sync
```

Expected: resolves without error, `python_jose` and `passlib` appear in `.venv`.

- [ ] **Step 3: Commit**

```bash
git add pyproject.toml uv.lock
git commit -m "chore: add python-jose and passlib deps"
```

---

## Task 2: Add User model and owner_id to Project

**Files:**
- Modify: `apps/shared/db/models.py`

- [ ] **Step 1: Write the updated models.py**

Replace the full file content:

```python
from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import ARRAY, DateTime, ForeignKey, Numeric, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    projects: Mapped[list["Project"]] = relationship(back_populates="owner")


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    owner_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    slug: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(128), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="active")
    channels_active: Mapped[list[str]] = mapped_column(ARRAY(String), nullable=False)
    target_url: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    owner: Mapped["User"] = relationship(back_populates="projects")


class AgentRun(Base):
    __tablename__ = "agent_runs"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(ForeignKey("projects.id"), nullable=False)
    agent_type: Mapped[str] = mapped_column(String(32), nullable=False)
    trigger: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    error: Mapped[str | None] = mapped_column(Text)
    cost_usd: Mapped[Decimal | None] = mapped_column(Numeric(10, 4))
    langgraph_thread_id: Mapped[str | None] = mapped_column(String(64))


class UtmLink(Base):
    __tablename__ = "utm_links"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(ForeignKey("projects.id"), nullable=False)
    draft_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("drafts.id", use_alter=True, name="fk_utm_links_draft_id")
    )
    short_code: Mapped[str] = mapped_column(String(16), unique=True, nullable=False)
    target_url: Mapped[str] = mapped_column(Text, nullable=False)
    utm_source: Mapped[str | None] = mapped_column(String(32))
    utm_medium: Mapped[str | None] = mapped_column(String(32))
    utm_campaign: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    clicks: Mapped[list["Click"]] = relationship(back_populates="utm_link")


class Click(Base):
    __tablename__ = "clicks"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    utm_link_id: Mapped[UUID] = mapped_column(ForeignKey("utm_links.id"), nullable=False)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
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
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    external_id: Mapped[str | None] = mapped_column(String(128))


class CeoInput(Base):
    __tablename__ = "ceo_inputs"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    project_id: Mapped[UUID | None] = mapped_column(ForeignKey("projects.id"))
    source: Mapped[str] = mapped_column(String(32), nullable=False)
    raw_text: Mapped[str | None] = mapped_column(Text)
    attached_url: Mapped[str | None] = mapped_column(Text)
    consumed_in_run: Mapped[UUID | None] = mapped_column(ForeignKey("agent_runs.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ResearchSeen(Base):
    __tablename__ = "research_seen"
    __table_args__ = (UniqueConstraint("project_id", "url_hash", name="uq_research_project_url"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(ForeignKey("projects.id"), nullable=False)
    url_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    url: Mapped[str] = mapped_column(Text, nullable=False)
    seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
```

- [ ] **Step 2: Commit**

```bash
git add apps/shared/db/models.py
git commit -m "feat: add User model and owner_id to Project"
```

---

## Task 3: Reset Alembic — single fresh migration

**Files:**
- Delete: all 5 old `alembic/versions/*.py`
- Create: `alembic/versions/001_initial.py`

- [ ] **Step 1: Delete old migration files**

```bash
rm alembic/versions/2897ce7f930f_initial_schema.py \
   alembic/versions/3aee245d1742_add_use_alter_fk_utm_links_draft_id.py \
   alembic/versions/9bc983f32b8e_add_fk_utm_links_draft_id_constraint.py \
   alembic/versions/f422dae2e553_add_target_url_to_projects.py \
   alembic/versions/fd4ad8aaff70_convert_datetime_columns_to_timestamptz.py
```

- [ ] **Step 2: Create `alembic/versions/001_initial.py`**

```python
"""initial schema with users

Revision ID: 001
Revises:
Create Date: 2026-04-26
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("email", sa.String(255), nullable=False, unique=True),
        sa.Column("hashed_password", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )

    op.create_table(
        "projects",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("owner_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("slug", sa.String(64), nullable=False, unique=True),
        sa.Column("display_name", sa.String(128), nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="active"),
        sa.Column("channels_active", postgresql.ARRAY(sa.String()), nullable=False),
        sa.Column("target_url", sa.Text(), nullable=False, server_default=""),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )

    op.create_table(
        "agent_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("projects.id"), nullable=False),
        sa.Column("agent_type", sa.String(32), nullable=False),
        sa.Column("trigger", sa.String(16), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("cost_usd", sa.Numeric(10, 4), nullable=True),
        sa.Column("langgraph_thread_id", sa.String(64), nullable=True),
    )

    op.create_table(
        "drafts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("projects.id"), nullable=False),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("agent_runs.id"), nullable=False),
        sa.Column("channel", sa.String(16), nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="pending"),
        sa.Column("topic", sa.Text(), nullable=False),
        sa.Column("content", postgresql.JSONB(), nullable=False),
        sa.Column("hypothesis_tag", sa.String(64), nullable=True),
        sa.Column("utm_link_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("ceo_notes", sa.Text(), nullable=True),
        sa.Column("edited_content", postgresql.JSONB(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("external_id", sa.String(128), nullable=True),
    )

    op.create_table(
        "utm_links",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("projects.id"), nullable=False),
        sa.Column(
            "draft_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("drafts.id", use_alter=True, name="fk_utm_links_draft_id"),
            nullable=True,
        ),
        sa.Column("short_code", sa.String(16), nullable=False, unique=True),
        sa.Column("target_url", sa.Text(), nullable=False),
        sa.Column("utm_source", sa.String(32), nullable=True),
        sa.Column("utm_medium", sa.String(32), nullable=True),
        sa.Column("utm_campaign", sa.String(64), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )

    op.create_foreign_key(
        "fk_drafts_utm_link_id",
        "drafts",
        "utm_links",
        ["utm_link_id"],
        ["id"],
    )

    op.create_table(
        "clicks",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("utm_link_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("utm_links.id"), nullable=False),
        sa.Column(
            "ts",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("ip_hash", sa.String(64), nullable=True),
        sa.Column("user_agent", sa.Text(), nullable=True),
        sa.Column("referrer", sa.Text(), nullable=True),
    )

    op.create_table(
        "ceo_inputs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("projects.id"), nullable=True),
        sa.Column("source", sa.String(32), nullable=False),
        sa.Column("raw_text", sa.Text(), nullable=True),
        sa.Column("attached_url", sa.Text(), nullable=True),
        sa.Column("consumed_in_run", postgresql.UUID(as_uuid=True), sa.ForeignKey("agent_runs.id"), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )

    op.create_table(
        "research_seen",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("projects.id"), nullable=False),
        sa.Column("url_hash", sa.String(64), nullable=False),
        sa.Column("url", sa.Text(), nullable=False),
        sa.Column(
            "seen_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.UniqueConstraint("project_id", "url_hash", name="uq_research_project_url"),
    )


def downgrade() -> None:
    op.drop_table("research_seen")
    op.drop_table("ceo_inputs")
    op.drop_table("clicks")
    op.drop_constraint("fk_utm_links_draft_id", "utm_links", type_="foreignkey")
    op.drop_constraint("fk_drafts_utm_link_id", "drafts", type_="foreignkey")
    op.drop_table("utm_links")
    op.drop_table("drafts")
    op.drop_table("agent_runs")
    op.drop_table("projects")
    op.drop_table("users")
```

- [ ] **Step 3: Drop existing DB and apply fresh migration**

```bash
docker compose down -v
docker compose up -d postgres
uv run alembic upgrade head
```

Expected: `Running upgrade  -> 001` with no errors.

- [ ] **Step 4: Commit**

```bash
git add alembic/versions/
git commit -m "feat: reset migrations — single initial schema with users table"
```

---

## Task 4: Update Settings — remove token, add secret_key

**Files:**
- Modify: `apps/shared/config.py`
- Modify: `.env.example`
- Modify: `.env` (manually — not committed)

- [ ] **Step 1: Write updated config.py**

```python
import re
from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str

    @field_validator("database_url", mode="before")
    @classmethod
    def normalize_db_scheme(cls, v: str) -> str:
        return re.sub(r"^postgres(?:ql)?://", "postgresql+asyncpg://", v)

    anthropic_api_key: str = ""
    tavily_api_key: str = ""

    x_api_key: str = ""
    x_api_secret: str = ""
    x_access_token: str = ""
    x_access_token_secret: str = ""

    secret_key: str
    jwt_expire_days: int = 7

    active_project_slug: str = "kbtu-bot"
    data_dir: Path = Field(default=Path("./data"))
    shortener_base_url: str = "http://localhost:8000"
    marketer_cron: str = "0 10 * * 1,3,5"


@lru_cache
def get_settings() -> Settings:
    return Settings()
```

- [ ] **Step 2: Update .env.example**

Replace the `DASHBOARD_AUTH_TOKEN` block with:

```
# JWT signing key — generate with: python -c "import secrets; print(secrets.token_hex(32))"
SECRET_KEY=change-me-to-a-long-random-hex-string
```

- [ ] **Step 3: Update your local .env**

In `.env`, remove `DASHBOARD_AUTH_TOKEN=...` and add:
```
SECRET_KEY=<run: python -c "import secrets; print(secrets.token_hex(32))">
```

- [ ] **Step 4: Commit**

```bash
git add apps/shared/config.py .env.example
git commit -m "feat: replace DASHBOARD_AUTH_TOKEN with SECRET_KEY for JWT signing"
```

---

## Task 5: Rewrite auth.py — JWT helpers + require_user dependency

**Files:**
- Modify: `apps/dashboard/api/auth.py`

- [ ] **Step 1: Write the new auth.py**

```python
from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import HTTPException, Request, status
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy import select

from apps.shared.config import get_settings
from apps.shared.db.models import User
from apps.shared.db.session import _get_factory

_pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

ALGORITHM = "HS256"
COOKIE_NAME = "access_token"


def hash_password(password: str) -> str:
    return _pwd_context.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    return _pwd_context.verify(plain, hashed)


def create_access_token(user_id: UUID) -> str:
    settings = get_settings()
    expire = datetime.now(timezone.utc) + timedelta(days=settings.jwt_expire_days)
    return jwt.encode(
        {"sub": str(user_id), "exp": expire},
        settings.secret_key,
        algorithm=ALGORITHM,
    )


async def require_user(request: Request) -> User:
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "not authenticated")
    try:
        payload = jwt.decode(token, get_settings().secret_key, algorithms=[ALGORITHM])
        user_id = UUID(payload["sub"])
    except (JWTError, KeyError, ValueError):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid token")

    async with _get_factory()() as session:
        user = await session.get(User, user_id)
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "user not found")
    return user
```

- [ ] **Step 2: Commit**

```bash
git add apps/dashboard/api/auth.py
git commit -m "feat: replace require_bearer with JWT require_user dependency"
```

---

## Task 6: Create auth_router.py — register/login/logout/me

**Files:**
- Create: `apps/dashboard/api/auth_router.py`

- [ ] **Step 1: Write auth_router.py**

```python
from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, EmailStr
from sqlalchemy import select

from apps.dashboard.api.auth import (
    COOKIE_NAME,
    create_access_token,
    hash_password,
    require_user,
    verify_password,
)
from apps.shared.config import get_settings
from apps.shared.db.models import User
from apps.shared.db.session import _get_factory

router = APIRouter(prefix="/api/auth")


class AuthBody(BaseModel):
    email: str
    password: str


def _set_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        max_age=get_settings().jwt_expire_days * 86400,
        path="/",
    )


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(body: AuthBody, response: Response) -> dict:
    async with _get_factory()() as session:
        existing = (
            await session.execute(select(User).where(User.email == body.email))
        ).scalar_one_or_none()
        if existing:
            raise HTTPException(status.HTTP_409_CONFLICT, "email already registered")
        user = User(email=body.email, hashed_password=hash_password(body.password))
        session.add(user)
        await session.commit()
        await session.refresh(user)

    _set_cookie(response, create_access_token(user.id))
    return {"ok": True}


@router.post("/login")
async def login(body: AuthBody, response: Response) -> dict:
    async with _get_factory()() as session:
        user = (
            await session.execute(select(User).where(User.email == body.email))
        ).scalar_one_or_none()

    if user is None or not verify_password(body.password, user.hashed_password):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid credentials")

    _set_cookie(response, create_access_token(user.id))
    return {"ok": True}


@router.post("/logout")
async def logout(response: Response) -> dict:
    response.delete_cookie(key=COOKIE_NAME, path="/")
    return {"ok": True}


@router.get("/me")
async def me(user: User = Depends(require_user)) -> dict:
    return {"id": str(user.id), "email": user.email}
```

- [ ] **Step 2: Commit**

```bash
git add apps/dashboard/api/auth_router.py
git commit -m "feat: add /api/auth register/login/logout/me endpoints"
```

---

## Task 7: Wire auth_router into main.py

**Files:**
- Modify: `apps/dashboard/api/main.py`

- [ ] **Step 1: Update main.py**

```python
from fastapi import FastAPI

from apps.dashboard.api.analytics_router import router as analytics_router
from apps.dashboard.api.auth_router import router as auth_router
from apps.dashboard.api.drafts import router as drafts_router
from apps.dashboard.api.memory import router as memory_router
from apps.dashboard.api.onboarding import router as onboarding_router
from apps.dashboard.api.projects import router as projects_router
from apps.dashboard.api.runs import router as runs_router
from apps.dashboard.api.shortener import router as shortener_router

app = FastAPI(title="Solo-Business Dashboard API")


@app.get("/health")
async def health() -> dict:
    return {"ok": True}


app.include_router(auth_router)
app.include_router(projects_router)
app.include_router(drafts_router)
app.include_router(memory_router)
app.include_router(analytics_router)
app.include_router(runs_router)
app.include_router(onboarding_router)
app.include_router(shortener_router)
```

- [ ] **Step 2: Commit**

```bash
git add apps/dashboard/api/main.py
git commit -m "feat: wire auth_router into FastAPI app"
```

---

## Task 8: Update all protected routers — require_user + owner isolation

**Files:**
- Modify: `apps/dashboard/api/projects.py`
- Modify: `apps/dashboard/api/drafts.py`
- Modify: `apps/dashboard/api/analytics_router.py`
- Modify: `apps/dashboard/api/runs.py`
- Modify: `apps/dashboard/api/memory.py`
- Modify: `apps/dashboard/api/onboarding.py`

- [ ] **Step 1: Write updated projects.py**

```python
from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import func, select

from apps.dashboard.api.auth import require_user
from apps.shared.config import get_settings
from apps.shared.db.models import AgentRun, Draft, Project, User
from apps.shared.db.session import _get_factory

router = APIRouter(prefix="/api/projects", dependencies=[Depends(require_user)])

_MARKETER_TEMPLATE = """\
# Marketer Memory: {slug}

## Brand & Voice
- Tone:
- Запретные темы:
- Глоссарий:

## ICP
- Кто: {one_liner}
- Боли:
- Где обитают:

## Content Strategy
- Pillars:
- Cadence:
- Forbidden formats:

## Email Strategy

## Research Notes

## Competitors

## Calendar

## Decisions Log

## Performance Log
"""


class CreateProjectBody(BaseModel):
    slug: str
    display_name: str
    one_liner: str
    target_url: str | None = None
    channels_active: list[str]


@router.get("")
async def list_projects(user: User = Depends(require_user)) -> dict:
    async with _get_factory()() as session:
        projects = (
            await session.execute(select(Project).where(Project.owner_id == user.id))
        ).scalars().all()
        result = []
        for p in projects:
            pending = (
                await session.execute(
                    select(func.count()).where(Draft.project_id == p.id, Draft.status == "pending")
                )
            ).scalar_one()
            published = (
                await session.execute(
                    select(func.count()).where(
                        Draft.project_id == p.id, Draft.status == "published"
                    )
                )
            ).scalar_one()
            last_run = (
                await session.execute(
                    select(func.max(AgentRun.started_at)).where(AgentRun.project_id == p.id)
                )
            ).scalar_one()
            result.append(
                {
                    "slug": p.slug,
                    "display_name": p.display_name,
                    "status": p.status,
                    "channels_active": p.channels_active,
                    "target_url": p.target_url,
                    "pending_count": pending,
                    "published_count": published,
                    "last_run_at": last_run.isoformat() if last_run else None,
                }
            )
        return {"projects": result}


@router.post("")
async def create_project(
    body: CreateProjectBody, user: User = Depends(require_user)
) -> dict:
    async with _get_factory()() as session:
        existing = (
            await session.execute(select(Project).where(Project.slug == body.slug))
        ).scalar_one_or_none()
        if existing:
            raise HTTPException(409, f"project {body.slug!r} already exists")
        p = Project(
            owner_id=user.id,
            slug=body.slug,
            display_name=body.display_name,
            status="paused",
            channels_active=body.channels_active,
            target_url=body.target_url or "",
        )
        session.add(p)
        await session.commit()

    data_dir: Path = get_settings().data_dir
    proj_dir = data_dir / body.slug
    proj_dir.mkdir(parents=True, exist_ok=True)
    marketer_path = proj_dir / "marketer.md"
    if not marketer_path.exists():
        marketer_path.write_text(
            _MARKETER_TEMPLATE.format(slug=body.slug, one_liner=body.one_liner)
        )

    return {"ok": True, "slug": body.slug}
```

- [ ] **Step 2: Write updated drafts.py**

```python
from datetime import date
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.dashboard.api.auth import require_user
from apps.worker.graphs.publish import publish_approved_draft
from apps.worker.mcp_client import MemoryStore
from apps.worker.mcp_client import approve as approve_db
from apps.worker.mcp_client import list_pending
from apps.worker.mcp_client import reject as reject_db
from apps.shared.config import get_settings
from apps.shared.db.models import Draft, Project, User
from apps.shared.db.session import _get_factory

router = APIRouter(prefix="/api/projects/{slug}", dependencies=[Depends(require_user)])


class ApproveBody(BaseModel):
    edited_content: dict | None = None


class RejectBody(BaseModel):
    reason: str


async def _get_project(session: AsyncSession, slug: str, user_id: UUID) -> Project:
    proj = (
        await session.execute(
            select(Project).where(Project.slug == slug, Project.owner_id == user_id)
        )
    ).scalar_one_or_none()
    if proj is None:
        raise HTTPException(404, f"project {slug!r} not found")
    return proj


@router.get("/drafts")
async def list_drafts(slug: str, user: User = Depends(require_user)) -> dict:
    async with _get_factory()() as session:
        proj = await _get_project(session, slug, user.id)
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
    slug: str,
    draft_id: UUID,
    body: ApproveBody,
    bg: BackgroundTasks,
    user: User = Depends(require_user),
) -> dict:
    async with _get_factory()() as session:
        await _get_project(session, slug, user.id)
        await approve_db(session, draft_id, edited_content=body.edited_content)
    bg.add_task(publish_approved_draft, draft_id)
    return {"ok": True, "draft_id": str(draft_id)}


@router.post("/drafts/{draft_id}/reject")
async def reject_draft(
    slug: str,
    draft_id: UUID,
    body: RejectBody,
    user: User = Depends(require_user),
) -> dict:
    async with _get_factory()() as session:
        await _get_project(session, slug, user.id)
        await reject_db(session, draft_id, reason=body.reason)
        d = await session.get(Draft, draft_id)
        topic = d.topic if d else "(unknown)"

    store = MemoryStore(data_dir=get_settings().data_dir)
    line = f"- {date.today().isoformat()} REJECT [{slug}]: {topic}: {body.reason}"
    store.append_section(slug, "marketer", "Decisions Log", line)
    return {"ok": True, "draft_id": str(draft_id)}
```

- [ ] **Step 3: Write updated analytics_router.py**

```python
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select

from apps.dashboard.api.auth import require_user
from apps.shared.db.models import AgentRun, Click, Draft, Project, User, UtmLink
from apps.shared.db.session import _get_factory

router = APIRouter(prefix="/api/projects", dependencies=[Depends(require_user)])


@router.get("/{slug}/analytics")
async def get_analytics(slug: str, user: User = Depends(require_user)) -> dict:
    async with _get_factory()() as session:
        proj = (
            await session.execute(
                select(Project).where(Project.slug == slug, Project.owner_id == user.id)
            )
        ).scalar_one_or_none()
        if proj is None:
            raise HTTPException(404, f"project {slug!r} not found")

        total_clicks = (
            await session.execute(
                select(func.count(Click.id))
                .join(UtmLink, Click.utm_link_id == UtmLink.id)
                .where(UtmLink.project_id == proj.id)
            )
        ).scalar_one()

        decided = (
            await session.execute(
                select(Draft.status, func.count().label("cnt"))
                .where(Draft.project_id == proj.id, Draft.status.in_(["published", "rejected"]))
                .group_by(Draft.status)
            )
        ).all()
        decided_map = {row.status: row.cnt for row in decided}
        published = decided_map.get("published", 0)
        rejected = decided_map.get("rejected", 0)
        total_decided = published + rejected
        approve_rate = round(published / total_decided, 4) if total_decided > 0 else 0.0

        costs = (
            (
                await session.execute(
                    select(AgentRun.cost_usd)
                    .where(AgentRun.project_id == proj.id, AgentRun.cost_usd.isnot(None))
                    .order_by(AgentRun.started_at.desc())
                    .limit(5)
                )
            )
            .scalars()
            .all()
        )
        avg_cost = float(sum(costs) / len(costs)) if costs else None

        click_rows = (
            await session.execute(
                select(Draft.id, Draft.topic, Draft.channel, func.count(Click.id).label("clicks"))
                .join(UtmLink, UtmLink.draft_id == Draft.id, isouter=True)
                .join(Click, Click.utm_link_id == UtmLink.id, isouter=True)
                .where(Draft.project_id == proj.id, Draft.status == "published")
                .group_by(Draft.id, Draft.topic, Draft.channel)
                .order_by(func.count(Click.id).desc())
            )
        ).all()

        return {
            "total_clicks": total_clicks,
            "approve_rate": approve_rate,
            "avg_cost_usd": avg_cost,
            "drafts_by_clicks": [
                {
                    "draft_id": str(row.id),
                    "topic": row.topic,
                    "channel": row.channel,
                    "clicks": row.clicks,
                }
                for row in click_rows
            ],
        }
```

- [ ] **Step 4: Write updated runs.py**

```python
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy import select

from apps.dashboard.api.auth import require_user
from apps.shared.db.models import AgentRun, Draft, Project, User
from apps.shared.db.session import _get_factory

router = APIRouter(prefix="/api/projects", dependencies=[Depends(require_user)])


@router.get("/{slug}/runs")
async def list_runs(slug: str, user: User = Depends(require_user)) -> dict:
    async with _get_factory()() as session:
        proj = (
            await session.execute(
                select(Project).where(Project.slug == slug, Project.owner_id == user.id)
            )
        ).scalar_one_or_none()
        if proj is None:
            raise HTTPException(404, f"project {slug!r} not found")

        runs = (
            (
                await session.execute(
                    select(AgentRun)
                    .where(AgentRun.project_id == proj.id)
                    .order_by(AgentRun.started_at.desc())
                    .limit(50)
                )
            )
            .scalars()
            .all()
        )

        result = []
        for run in runs:
            drafts = (
                (await session.execute(select(Draft).where(Draft.run_id == run.id))).scalars().all()
            )
            duration_s = None
            if run.finished_at and run.started_at:
                duration_s = int((run.finished_at - run.started_at).total_seconds())
            result.append(
                {
                    "id": str(run.id),
                    "trigger": run.trigger,
                    "status": run.status,
                    "started_at": run.started_at.isoformat(),
                    "finished_at": run.finished_at.isoformat() if run.finished_at else None,
                    "duration_s": duration_s,
                    "error": run.error,
                    "cost_usd": str(run.cost_usd) if run.cost_usd is not None else None,
                    "draft_count": len(drafts),
                }
            )
        return {"runs": result}


@router.post("/{slug}/runs")
async def trigger_run(
    slug: str, bg: BackgroundTasks, user: User = Depends(require_user)
) -> dict:
    from apps.worker.graphs.marketer import run_marketer_for_project

    async with _get_factory()() as session:
        proj = (
            await session.execute(
                select(Project).where(Project.slug == slug, Project.owner_id == user.id)
            )
        ).scalar_one_or_none()
        if proj is None:
            raise HTTPException(404, f"project {slug!r} not found")
        target_url = proj.target_url or f"https://{slug}.example.com"

    async def _run():
        await run_marketer_for_project(project_slug=slug, target_url=target_url)

    bg.add_task(_run)
    return {"ok": True}
```

- [ ] **Step 5: Write updated memory.py**

```python
import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select

from apps.dashboard.api.auth import require_user
from apps.shared.config import get_settings
from apps.shared.db.models import Project, User
from apps.shared.db.session import _get_factory

router = APIRouter(prefix="/api/projects", dependencies=[Depends(require_user)])


class SaveMemoryBody(BaseModel):
    content: str


def _marketer_path(slug: str) -> Path:
    return get_settings().data_dir / slug / "marketer.md"


async def _verify_project_owner(slug: str, user_id) -> None:
    async with _get_factory()() as session:
        proj = (
            await session.execute(
                select(Project).where(Project.slug == slug, Project.owner_id == user_id)
            )
        ).scalar_one_or_none()
    if proj is None:
        raise HTTPException(404, f"project {slug!r} not found")


@router.get("/{slug}/memory")
async def get_memory(slug: str, user: User = Depends(require_user)) -> dict:
    await _verify_project_owner(slug, user.id)
    path = _marketer_path(slug)
    if not path.exists():
        raise HTTPException(404, f"marketer.md not found for project {slug!r}")
    content = path.read_text(encoding="utf-8")
    updated_at = path.stat().st_mtime
    updated_iso = datetime.datetime.fromtimestamp(updated_at, tz=datetime.timezone.utc).isoformat()
    return {"content": content, "updated_at": updated_iso}


@router.put("/{slug}/memory")
async def save_memory(
    slug: str, body: SaveMemoryBody, user: User = Depends(require_user)
) -> dict:
    await _verify_project_owner(slug, user.id)
    path = _marketer_path(slug)
    if not path.parent.exists():
        raise HTTPException(404, f"project directory not found for {slug!r}")
    path.write_text(body.content, encoding="utf-8")
    return {"ok": True}
```

- [ ] **Step 6: Write updated onboarding.py**

```python
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select

from apps.dashboard.api.auth import require_user
from apps.shared.config import get_settings
from apps.shared.db.models import Project, User
from apps.shared.db.session import _get_factory

router = APIRouter(prefix="/api/projects", dependencies=[Depends(require_user)])


class ConfirmBody(BaseModel):
    content: str
    answers: dict[str, str] = {}


@router.post("/{slug}/onboarding/confirm")
async def confirm_onboarding(
    slug: str, body: ConfirmBody, user: User = Depends(require_user)
) -> dict:
    async with _get_factory()() as session:
        proj = (
            await session.execute(
                select(Project).where(Project.slug == slug, Project.owner_id == user.id)
            )
        ).scalar_one_or_none()
        if proj is None:
            raise HTTPException(404, f"project {slug!r} not found")
        proj.status = "active"
        await session.commit()

    marketer_path = get_settings().data_dir / slug / "marketer.md"
    marketer_path.write_text(body.content, encoding="utf-8")

    return {"ok": True}
```

- [ ] **Step 7: Commit all router updates**

```bash
git add apps/dashboard/api/projects.py \
        apps/dashboard/api/drafts.py \
        apps/dashboard/api/analytics_router.py \
        apps/dashboard/api/runs.py \
        apps/dashboard/api/memory.py \
        apps/dashboard/api/onboarding.py
git commit -m "feat: replace require_bearer with require_user + owner_id filtering in all routers"
```

---

## Task 9: Update test conftest — add authed_client fixture

**Files:**
- Modify: `tests/conftest.py`

- [ ] **Step 1: Write updated conftest.py**

The `authed_client` fixture registers a fresh user and returns an `AsyncClient` with the JWT cookie already set (httpx stores `Set-Cookie` responses in its cookie jar automatically).

```python
from collections.abc import AsyncIterator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from apps.shared.config import get_settings
from apps.shared.db.models import Base


@pytest_asyncio.fixture(scope="session")
async def engine():
    eng = create_async_engine(get_settings().database_url, echo=False)
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield eng
    await eng.dispose()


@pytest_asyncio.fixture
async def session(engine) -> AsyncIterator[AsyncSession]:
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as s:
        yield s
        await s.rollback()


@pytest_asyncio.fixture
async def authed_client(monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "test-secret-key-for-testing-only")
    from apps.shared.config import get_settings
    get_settings.cache_clear()
    from apps.dashboard.api.main import app
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        import uuid
        email = f"test-{uuid.uuid4().hex[:8]}@example.com"
        r = await c.post("/api/auth/register", json={"email": email, "password": "testpass123"})
        assert r.status_code == 201, f"register failed: {r.text}"
        yield c
```

- [ ] **Step 2: Commit**

```bash
git add tests/conftest.py
git commit -m "test: add authed_client fixture for cookie-based auth"
```

---

## Task 10: Rewrite test_dashboard_auth.py

**Files:**
- Modify: `tests/integration/test_dashboard_auth.py`

- [ ] **Step 1: Write the new test file**

```python
import pytest
from httpx import ASGITransport, AsyncClient


@pytest.fixture
async def client(monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "test-secret-key-for-testing-only")
    from apps.shared.config import get_settings
    get_settings.cache_clear()
    from apps.dashboard.api.main import app
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


async def test_health_is_public(client):
    r = await client.get("/health")
    assert r.status_code == 200


async def test_register_creates_user_and_sets_cookie(client):
    r = await client.post(
        "/api/auth/register",
        json={"email": "new@example.com", "password": "password123"},
    )
    assert r.status_code == 201
    assert r.json() == {"ok": True}
    assert "access_token" in client.cookies


async def test_register_duplicate_email_returns_409(client):
    body = {"email": "dup@example.com", "password": "password123"}
    await client.post("/api/auth/register", json=body)
    r = await client.post("/api/auth/register", json=body)
    assert r.status_code == 409


async def test_login_valid_credentials_sets_cookie(client):
    await client.post(
        "/api/auth/register",
        json={"email": "login@example.com", "password": "password123"},
    )
    client.cookies.clear()
    r = await client.post(
        "/api/auth/login",
        json={"email": "login@example.com", "password": "password123"},
    )
    assert r.status_code == 200
    assert "access_token" in client.cookies


async def test_login_wrong_password_returns_401(client):
    await client.post(
        "/api/auth/register",
        json={"email": "wrong@example.com", "password": "correct"},
    )
    r = await client.post(
        "/api/auth/login",
        json={"email": "wrong@example.com", "password": "incorrect"},
    )
    assert r.status_code == 401


async def test_me_returns_current_user(client):
    await client.post(
        "/api/auth/register",
        json={"email": "me@example.com", "password": "password123"},
    )
    r = await client.get("/api/auth/me")
    assert r.status_code == 200
    assert r.json()["email"] == "me@example.com"


async def test_me_without_cookie_returns_401(client):
    r = await client.get("/api/auth/me")
    assert r.status_code == 401


async def test_drafts_without_cookie_returns_401(client):
    r = await client.get("/api/projects/any-slug/drafts")
    assert r.status_code == 401


async def test_logout_clears_cookie(client):
    await client.post(
        "/api/auth/register",
        json={"email": "logout@example.com", "password": "password123"},
    )
    r = await client.post("/api/auth/logout")
    assert r.status_code == 200
    assert client.cookies.get("access_token") is None
```

- [ ] **Step 2: Run the auth tests**

```bash
uv run pytest tests/integration/test_dashboard_auth.py -v
```

Expected: all 9 tests pass.

- [ ] **Step 3: Commit**

```bash
git add tests/integration/test_dashboard_auth.py
git commit -m "test: rewrite auth tests for cookie-based JWT auth"
```

---

## Task 11: Update remaining integration tests

**Files:**
- Modify: `tests/integration/test_drafts_endpoint.py`
- Modify: `tests/integration/test_approve_reject_endpoints.py`
- Modify: `tests/integration/test_projects_endpoint.py`
- Modify: `tests/integration/test_analytics_runs_endpoint.py`
- Modify: `tests/integration/test_memory_endpoint.py`
- Modify: `tests/integration/test_onboarding_endpoint.py`
- Modify: `tests/integration/test_shortener_endpoint.py`

The pattern for all these files is the same:
1. Replace the `client` fixture (which used `monkeypatch` + `DASHBOARD_AUTH_TOKEN`) with a reference to the shared `authed_client` fixture from conftest.
2. Remove `headers={"Authorization": "Bearer secret"}` from every request — the cookie is sent automatically.
3. Any `Project` created in a `seed` fixture must include `owner_id`. Get the user ID from `GET /api/auth/me` via the client, or create the User directly via the `session` fixture.

- [ ] **Step 1: Write updated test_drafts_endpoint.py**

```python
from datetime import datetime, timezone
from uuid import UUID

import pytest
from httpx import AsyncClient

from apps.shared.db.models import AgentRun, Draft, Project, User
from apps.dashboard.api.auth import hash_password


@pytest.fixture
async def seed(authed_client: AsyncClient, session):
    me = (await authed_client.get("/api/auth/me")).json()
    user_id = UUID(me["id"])

    from uuid import uuid4
    slug = f"proj-{uuid4().hex[:6]}"
    p = Project(owner_id=user_id, slug=slug, display_name="K", status="active", channels_active=["x"])
    session.add(p)
    await session.flush()
    r = AgentRun(
        project_id=p.id,
        agent_type="marketer",
        trigger="cron",
        status="success",
        started_at=datetime.now(timezone.utc),
    )
    session.add(r)
    await session.flush()
    d1 = Draft(project_id=p.id, run_id=r.id, channel="x", status="pending", topic="t1", content={"body": "first"})
    d2 = Draft(project_id=p.id, run_id=r.id, channel="x", status="approved", topic="t2", content={"body": "second"})
    session.add_all([d1, d2])
    await session.commit()
    return p


async def test_list_drafts_returns_only_pending(authed_client: AsyncClient, seed):
    r = await authed_client.get(f"/api/projects/{seed.slug}/drafts")
    assert r.status_code == 200
    data = r.json()
    assert len(data["drafts"]) == 1
    assert data["drafts"][0]["topic"] == "t1"


async def test_list_drafts_unknown_project_returns_404(authed_client: AsyncClient):
    r = await authed_client.get("/api/projects/no-such-project/drafts")
    assert r.status_code == 404
```

- [ ] **Step 2: Update the remaining test files — apply the same pattern**

For each file below, make these changes:
  - Remove the per-file `client` fixture (which monkeypatched `DASHBOARD_AUTH_TOKEN`)
  - Rename `client` parameter to `authed_client` in all test functions and seed fixtures
  - Remove all `headers={"Authorization": "Bearer secret"}` from requests
  - Add `owner_id=user_id` to any `Project(...)` constructor in seed fixtures, getting `user_id` with:
    ```python
    me = (await authed_client.get("/api/auth/me")).json()
    user_id = UUID(me["id"])
    ```

Files to update: `test_approve_reject_endpoints.py`, `test_projects_endpoint.py`, `test_analytics_runs_endpoint.py`, `test_memory_endpoint.py`, `test_onboarding_endpoint.py`, `test_shortener_endpoint.py`.

- [ ] **Step 3: Run all integration tests**

```bash
uv run pytest tests/integration/ -v
```

Expected: all tests pass.

- [ ] **Step 4: Commit**

```bash
git add tests/integration/
git commit -m "test: update all integration tests for cookie-based auth + owner_id"
```

---

## Task 12: Frontend — rewrite login page

**Files:**
- Modify: `apps/dashboard/web/app/login/page.tsx`

- [ ] **Step 1: Write the new login page**

```tsx
'use client';
import { useState } from 'react';
import { useRouter } from 'next/navigation';
import Link from 'next/link';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { api } from '@/lib/api';

export default function LoginPage() {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const router = useRouter();

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError('');
    try {
      await api.login(email, password);
      router.push('/projects');
    } catch {
      setError('Неверный email или пароль');
    }
  }

  return (
    <main className="max-w-md mx-auto mt-20 p-6 space-y-4">
      <h1 className="text-2xl font-semibold">Войти</h1>
      <form onSubmit={handleSubmit} className="space-y-3">
        <div>
          <Label htmlFor="email">Email</Label>
          <Input
            id="email"
            type="email"
            value={email}
            onChange={e => setEmail(e.target.value)}
            required
          />
        </div>
        <div>
          <Label htmlFor="password">Пароль</Label>
          <Input
            id="password"
            type="password"
            value={password}
            onChange={e => setPassword(e.target.value)}
            required
          />
        </div>
        {error && <p className="text-red-500 text-sm">{error}</p>}
        <Button type="submit" className="w-full">Войти</Button>
      </form>
      <p className="text-sm text-center text-gray-400">
        Нет аккаунта?{' '}
        <Link href="/register" className="text-white underline">Зарегистрироваться</Link>
      </p>
    </main>
  );
}
```

- [ ] **Step 2: Commit**

```bash
git add apps/dashboard/web/app/login/page.tsx
git commit -m "feat: rewrite login page with email/password form"
```

---

## Task 13: Frontend — create register page

**Files:**
- Create: `apps/dashboard/web/app/register/page.tsx`

- [ ] **Step 1: Write register/page.tsx**

```tsx
'use client';
import { useState } from 'react';
import { useRouter } from 'next/navigation';
import Link from 'next/link';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { api } from '@/lib/api';

export default function RegisterPage() {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirm, setConfirm] = useState('');
  const [error, setError] = useState('');
  const router = useRouter();

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError('');
    if (password !== confirm) {
      setError('Пароли не совпадают');
      return;
    }
    try {
      await api.register(email, password);
      router.push('/projects');
    } catch {
      setError('Этот email уже зарегистрирован');
    }
  }

  return (
    <main className="max-w-md mx-auto mt-20 p-6 space-y-4">
      <h1 className="text-2xl font-semibold">Регистрация</h1>
      <form onSubmit={handleSubmit} className="space-y-3">
        <div>
          <Label htmlFor="email">Email</Label>
          <Input
            id="email"
            type="email"
            value={email}
            onChange={e => setEmail(e.target.value)}
            required
          />
        </div>
        <div>
          <Label htmlFor="password">Пароль</Label>
          <Input
            id="password"
            type="password"
            value={password}
            onChange={e => setPassword(e.target.value)}
            required
          />
        </div>
        <div>
          <Label htmlFor="confirm">Подтвердите пароль</Label>
          <Input
            id="confirm"
            type="password"
            value={confirm}
            onChange={e => setConfirm(e.target.value)}
            required
          />
        </div>
        {error && <p className="text-red-500 text-sm">{error}</p>}
        <Button type="submit" className="w-full">Создать аккаунт</Button>
      </form>
      <p className="text-sm text-center text-gray-400">
        Уже есть аккаунт?{' '}
        <Link href="/login" className="text-white underline">Войти</Link>
      </p>
    </main>
  );
}
```

- [ ] **Step 2: Commit**

```bash
git add apps/dashboard/web/app/register/page.tsx
git commit -m "feat: add register page with email/password form"
```

---

## Task 14: Frontend — update api.ts

**Files:**
- Modify: `apps/dashboard/web/lib/api.ts`

- [ ] **Step 1: Replace the top of api.ts**

Replace the `getToken` function, the `apiFetch` function, and the `setToken`/`hasToken` exports with the cookie-based version. The full updated file:

```typescript
const API_BASE = process.env.NEXT_PUBLIC_API_BASE ?? 'http://localhost:8000';

async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    credentials: 'include',
    headers: {
      'Content-Type': 'application/json',
      ...(init.headers ?? {}),
    },
  });
  if (res.status === 401 && typeof window !== 'undefined') {
    window.location.href = '/login';
    throw new Error('401');
  }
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

export interface ProjectSummary {
  slug: string;
  display_name: string;
  status: 'active' | 'paused' | 'archived';
  channels_active: string[];
  target_url: string;
  pending_count: number;
  published_count: number;
  last_run_at: string | null;
}

export interface AnalyticsData {
  total_clicks: number;
  approve_rate: number;
  avg_cost_usd: number | null;
  drafts_by_clicks: { draft_id: string; topic: string; channel: string; clicks: number }[];
}

export interface AgentRunSummary {
  id: string;
  trigger: string;
  status: string;
  started_at: string;
  finished_at: string | null;
  error: string | null;
  cost_usd: string | null;
  draft_count: number;
}

export const api = {
  // Auth
  login(email: string, password: string) {
    return apiFetch<{ ok: boolean }>('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    });
  },
  register(email: string, password: string) {
    return apiFetch<{ ok: boolean }>('/api/auth/register', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    });
  },
  logout() {
    return apiFetch<{ ok: boolean }>('/api/auth/logout', { method: 'POST' });
  },
  me() {
    return apiFetch<{ id: string; email: string }>('/api/auth/me');
  },

  // Drafts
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

  // Projects
  listProjects() {
    return apiFetch<{ projects: ProjectSummary[] }>('/api/projects');
  },
  createProject(data: { slug: string; display_name: string; one_liner: string; target_url?: string; channels_active: string[] }) {
    return apiFetch<{ ok: boolean; slug: string }>('/api/projects', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  },

  // Memory
  getMemory(slug: string) {
    return apiFetch<{ content: string; updated_at: string | null }>(`/api/projects/${slug}/memory`);
  },
  saveMemory(slug: string, content: string) {
    return apiFetch<{ ok: boolean }>(`/api/projects/${slug}/memory`, {
      method: 'PUT',
      body: JSON.stringify({ content }),
    });
  },

  // Analytics
  getAnalytics(slug: string) {
    return apiFetch<AnalyticsData>(`/api/projects/${slug}/analytics`);
  },

  // Runs
  listRuns(slug: string) {
    return apiFetch<{ runs: AgentRunSummary[] }>(`/api/projects/${slug}/runs`);
  },
  triggerRun(slug: string) {
    return apiFetch<{ ok: boolean; run_id: string }>(`/api/projects/${slug}/runs`, { method: 'POST' });
  },

  // Onboarding
  confirmOnboarding(slug: string, content: string, answers: Record<string, string>) {
    return apiFetch<{ ok: boolean }>(`/api/projects/${slug}/onboarding/confirm`, {
      method: 'POST',
      body: JSON.stringify({ content, answers }),
    });
  },
};
```

- [ ] **Step 2: Commit**

```bash
git add apps/dashboard/web/lib/api.ts
git commit -m "feat: update api.ts — drop localStorage token, use cookie credentials"
```

---

## Task 15: Frontend — add route guard to dashboard layout

**Files:**
- Modify: `apps/dashboard/web/app/(dashboard)/layout.tsx`

- [ ] **Step 1: Write updated layout.tsx**

```tsx
'use client';
import { useEffect } from 'react';
import { useRouter } from 'next/navigation';
import Sidebar from './sidebar';
import { api } from '@/lib/api';

export default function DashboardLayout({ children }: { children: React.ReactNode }) {
  const router = useRouter();

  useEffect(() => {
    api.me().catch(() => router.replace('/login'));
  }, [router]);

  return (
    <div className="flex h-screen bg-[#0a0a0a] text-white overflow-hidden">
      <Sidebar />
      <main className="flex-1 overflow-auto">
        {children}
      </main>
    </div>
  );
}
```

- [ ] **Step 2: Commit**

```bash
git add apps/dashboard/web/app/(dashboard)/layout.tsx
git commit -m "feat: add auth guard to dashboard layout — redirect to /login on 401"
```

---

## Task 16: Lint + final check

- [ ] **Step 1: Run Python linter**

```bash
uv run ruff check .
uv run ruff format .
```

Fix any issues, then re-run until clean.

- [ ] **Step 2: Run all tests**

```bash
uv run pytest -v
```

Expected: all tests pass.

- [ ] **Step 3: Start the dev server and smoke test manually**

```bash
# Terminal 1
uv run uvicorn apps.dashboard.api.main:app --reload --port 8000

# Terminal 2
cd apps/dashboard/web && npm run dev
```

Open `http://localhost:3000` — should redirect to `/login`. Register a new account. Create a project. Verify it appears in the list. Open a second incognito window — register another account. Verify the second user's project list is empty (isolation works).

- [ ] **Step 4: Final commit**

```bash
git add -u
git commit -m "chore: lint cleanup after auth migration"
```
