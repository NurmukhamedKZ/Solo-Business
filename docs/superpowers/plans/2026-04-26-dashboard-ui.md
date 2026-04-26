# Dashboard UI Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a complete dark-minimal dashboard UI with 6 pages + shared sidebar shell, backed by 8 new FastAPI endpoints.

**Architecture:** App shell first — add `.dark` class to `<html>`, create `app/(dashboard)/layout.tsx` with a persistent sidebar, then build each page inside it. New API endpoints live in separate router files registered in `main.py`. All frontend API calls go through the extended `lib/api.ts`.

**Tech Stack:** Next.js 15 App Router, Tailwind CSS + shadcn/ui (dark mode via `.dark` class), FastAPI, SQLAlchemy async, pytest + httpx for API integration tests.

---

## File Map

| File | Action | Purpose |
|---|---|---|
| `shared/db/models.py` | Modify | Add nullable `target_url` to `Project` |
| `alembic/versions/<rev>_add_target_url.py` | Create | Migration for new column |
| `apps/dashboard/api/projects.py` | Create | `GET/POST /api/projects` |
| `apps/dashboard/api/memory.py` | Create | `GET/PUT /api/projects/{slug}/memory` |
| `apps/dashboard/api/analytics_router.py` | Create | `GET /api/projects/{slug}/analytics` |
| `apps/dashboard/api/runs.py` | Create | `GET/POST /api/projects/{slug}/runs` |
| `apps/dashboard/api/onboarding.py` | Create | `POST /api/projects/{slug}/onboarding/confirm` |
| `apps/dashboard/api/main.py` | Modify | Register all new routers |
| `apps/dashboard/web/app/layout.tsx` | Modify | Add `dark` class to `<html>` |
| `apps/dashboard/web/app/page.tsx` | Modify | Redirect to `/projects` |
| `apps/dashboard/web/app/login/page.tsx` | Modify | Redirect to `/projects` after login |
| `apps/dashboard/web/app/(dashboard)/layout.tsx` | Create | Sidebar shell (server component) |
| `apps/dashboard/web/app/(dashboard)/sidebar.tsx` | Create | Sidebar (client component) |
| `apps/dashboard/web/app/(dashboard)/projects/page.tsx` | Create | Projects list |
| `apps/dashboard/web/app/(dashboard)/projects/[slug]/queue/page.tsx` | Create | Queue (moved + redesigned) |
| `apps/dashboard/web/app/(dashboard)/projects/[slug]/memory/page.tsx` | Create | Memory editor |
| `apps/dashboard/web/app/(dashboard)/projects/[slug]/analytics/page.tsx` | Create | Analytics |
| `apps/dashboard/web/app/(dashboard)/projects/[slug]/runs/page.tsx` | Create | Runs history |
| `apps/dashboard/web/app/onboarding/new/page.tsx` | Create | Wizard step 1 entry |
| `apps/dashboard/web/app/onboarding/[slug]/page.tsx` | Create | Wizard steps 2–4 |
| `apps/dashboard/web/lib/api.ts` | Modify | All new API methods + types |
| `tests/integration/test_projects_endpoint.py` | Create | Projects API tests |
| `tests/integration/test_memory_endpoint.py` | Create | Memory API tests |
| `tests/integration/test_analytics_runs_endpoint.py` | Create | Analytics + runs API tests |
| `tests/integration/test_onboarding_endpoint.py` | Create | Onboarding confirm test |

---

### Task 1: DB model + migration — add `target_url` to projects

**Files:**
- Modify: `shared/db/models.py`
- Create: `alembic/versions/<rev>_add_target_url_to_projects.py`

- [ ] **Step 1: Add `target_url` to the Project model**

In `shared/db/models.py`, add this field after `channels_active`:

```python
    target_url: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
```

The full `Project` class after the change:

```python
class Project(Base):
    __tablename__ = "projects"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    slug: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(128), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="active")
    channels_active: Mapped[list[str]] = mapped_column(ARRAY(String), nullable=False)
    target_url: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
```

- [ ] **Step 2: Generate the migration**

```bash
uv run alembic revision --autogenerate -m "add target_url to projects"
```

Open the generated file in `alembic/versions/`. Verify the `upgrade()` function looks like:

```python
def upgrade() -> None:
    op.add_column('projects', sa.Column('target_url', sa.Text(), server_default='', nullable=False))
```

If `autogenerate` added anything unexpected (like recreating indexes), remove those lines.

- [ ] **Step 3: Apply the migration**

```bash
uv run alembic upgrade head
```

Expected: `Running upgrade <prev> -> <rev>, add target_url to projects`

- [ ] **Step 4: Commit**

```bash
git add shared/db/models.py alembic/versions/
git commit -m "feat: add target_url column to projects"
```

---

### Task 2: Dark theme + root layout updates

**Files:**
- Modify: `apps/dashboard/web/app/layout.tsx`
- Modify: `apps/dashboard/web/app/page.tsx`
- Modify: `apps/dashboard/web/app/login/page.tsx`

- [ ] **Step 1: Add `dark` class to `<html>` in root layout**

Replace `apps/dashboard/web/app/layout.tsx` with:

```tsx
import type { Metadata } from 'next';
import { Geist, Geist_Mono } from 'next/font/google';
import './globals.css';

const geistSans = Geist({ variable: '--font-geist-sans', subsets: ['latin'] });
const geistMono = Geist_Mono({ variable: '--font-geist-mono', subsets: ['latin'] });

export const metadata: Metadata = { title: 'Solo-Business' };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className="dark">
      <body className={`${geistSans.variable} ${geistMono.variable} antialiased`}>
        {children}
      </body>
    </html>
  );
}
```

- [ ] **Step 2: Update root page to redirect to /projects**

Replace `apps/dashboard/web/app/page.tsx` with:

```tsx
import { redirect } from 'next/navigation';

export default function Home() {
  redirect('/projects');
}
```

- [ ] **Step 3: Update login page to redirect to /projects after submit**

In `apps/dashboard/web/app/login/page.tsx`, change the `router.push` call from `/projects/kbtu-bot/queue` to `/projects`:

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
    router.push('/projects');
  }

  return (
    <main className="max-w-md mx-auto mt-20 p-6 space-y-4">
      <h1 className="text-2xl font-semibold">Solo-Business</h1>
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

- [ ] **Step 4: Commit**

```bash
git add apps/dashboard/web/app/layout.tsx apps/dashboard/web/app/page.tsx apps/dashboard/web/app/login/page.tsx
git commit -m "feat: dark theme + update login/root redirects"
```

---

### Task 3: Dashboard shell — sidebar layout

**Files:**
- Create: `apps/dashboard/web/app/(dashboard)/layout.tsx`
- Create: `apps/dashboard/web/app/(dashboard)/sidebar.tsx`

- [ ] **Step 1: Create the Sidebar client component**

Create `apps/dashboard/web/app/(dashboard)/sidebar.tsx`:

```tsx
'use client';
import Link from 'next/link';
import { useParams, usePathname, useRouter } from 'next/navigation';

const QueueIcon = () => (
  <svg width="13" height="13" viewBox="0 0 13 13" fill="none">
    <rect x="1" y="1" width="11" height="2.5" rx="1" stroke="currentColor" strokeWidth="1.1"/>
    <rect x="1" y="5.25" width="7" height="2.5" rx="1" stroke="currentColor" strokeWidth="1.1"/>
    <rect x="1" y="9.5" width="9" height="2.5" rx="1" stroke="currentColor" strokeWidth="1.1"/>
  </svg>
);

const MemoryIcon = () => (
  <svg width="13" height="13" viewBox="0 0 13 13" fill="none">
    <rect x="2" y="1" width="9" height="11" rx="1" stroke="currentColor" strokeWidth="1.1"/>
    <path d="M4 5h5M4 7.5h3" stroke="currentColor" strokeWidth="1.1" strokeLinecap="round"/>
  </svg>
);

const AnalyticsIcon = () => (
  <svg width="13" height="13" viewBox="0 0 13 13" fill="none">
    <path d="M1.5 11.5V8M4.5 11.5V5.5M7.5 11.5V3M10.5 11.5V1" stroke="currentColor" strokeWidth="1.1" strokeLinecap="round"/>
  </svg>
);

const RunsIcon = () => (
  <svg width="13" height="13" viewBox="0 0 13 13" fill="none">
    <circle cx="6.5" cy="6.5" r="5" stroke="currentColor" strokeWidth="1.1"/>
    <path d="M6.5 3.5v3l2 1.5" stroke="currentColor" strokeWidth="1.1" strokeLinecap="round"/>
  </svg>
);

const BackIcon = () => (
  <svg width="13" height="13" viewBox="0 0 13 13" fill="none">
    <path d="M8 2.5L3 6.5L8 10.5" stroke="currentColor" strokeWidth="1.1" strokeLinecap="round" strokeLinejoin="round"/>
  </svg>
);

const ChevronIcon = () => (
  <svg width="10" height="10" viewBox="0 0 10 10" fill="none">
    <path d="M2 3.5L5 6.5L8 3.5" stroke="currentColor" strokeWidth="1.2" strokeLinecap="round" strokeLinejoin="round"/>
  </svg>
);

interface NavItemProps {
  href: string;
  icon: React.ReactNode;
  label: string;
  badge?: number;
  active: boolean;
}

function NavItem({ href, icon, label, badge, active }: NavItemProps) {
  return (
    <Link
      href={href}
      className={`flex items-center gap-2 rounded-md px-2.5 py-1.5 text-[11px] transition-colors ${
        active
          ? 'bg-[#1a1a1a] border border-[#252525] text-white font-medium'
          : 'text-[#666] hover:text-[#aaa]'
      }`}
    >
      <span className={active ? 'text-white' : 'text-[#555]'}>{icon}</span>
      <span>{label}</span>
      {badge !== undefined && badge > 0 && (
        <span className="ml-auto bg-blue-500 text-white text-[9px] rounded-full px-1.5 py-0.5">
          {badge}
        </span>
      )}
    </Link>
  );
}

export default function Sidebar() {
  const pathname = usePathname();
  const params = useParams<{ slug?: string }>();
  const router = useRouter();
  const slug = params.slug;

  function isActive(segment: string) {
    return pathname.includes(`/${segment}`);
  }

  return (
    <aside className="w-[200px] bg-[#0d0d0d] border-r border-[#1a1a1a] flex flex-col flex-shrink-0 h-screen">
      {/* Brand */}
      <div className="px-4 py-[18px] border-b border-[#1a1a1a]">
        <span className="text-[13px] font-semibold text-white tracking-tight">Solo-Business</span>
      </div>

      {/* Project switcher */}
      <div className="p-2.5 pb-2">
        <p className="text-[9px] text-[#444] uppercase tracking-widest mb-1.5 px-1.5">Project</p>
        {slug ? (
          <button
            onClick={() => router.push('/projects')}
            className="flex items-center gap-2 w-full bg-[#1a1a1a] border border-[#222] rounded-md px-2.5 py-1.5 cursor-pointer hover:border-[#333]"
          >
            <span className="w-[18px] h-[18px] bg-blue-500 rounded flex items-center justify-center text-[8px] font-bold text-white flex-shrink-0">
              {slug[0].toUpperCase()}
            </span>
            <span className="text-[11px] text-[#e5e5e5] truncate flex-1 text-left">{slug}</span>
            <ChevronIcon />
          </button>
        ) : (
          <Link href="/projects" className="flex items-center gap-2 bg-[#1a1a1a] border border-[#222] rounded-md px-2.5 py-1.5">
            <span className="text-[11px] text-[#666]">Select project</span>
          </Link>
        )}
      </div>

      {/* Nav */}
      {slug && (
        <nav className="px-2.5 py-1 flex-1">
          <p className="text-[9px] text-[#444] uppercase tracking-widest mb-1.5 px-1.5 mt-2">Navigate</p>
          <div className="space-y-0.5">
            <NavItem href={`/projects/${slug}/queue`} icon={<QueueIcon />} label="Queue" active={isActive('queue')} />
            <NavItem href={`/projects/${slug}/memory`} icon={<MemoryIcon />} label="Memory" active={isActive('memory')} />
            <NavItem href={`/projects/${slug}/analytics`} icon={<AnalyticsIcon />} label="Analytics" active={isActive('analytics')} />
            <NavItem href={`/projects/${slug}/runs`} icon={<RunsIcon />} label="Runs" active={isActive('runs')} />
          </div>
        </nav>
      )}

      {/* Back to projects */}
      <div className="p-2.5 border-t border-[#1a1a1a]">
        <Link href="/projects" className="flex items-center gap-2 px-2.5 py-1.5 rounded-md text-[#555] hover:text-[#888] text-[11px]">
          <BackIcon />
          All projects
        </Link>
      </div>
    </aside>
  );
}
```

- [ ] **Step 2: Create the dashboard layout server component**

Create `apps/dashboard/web/app/(dashboard)/layout.tsx`:

```tsx
import Sidebar from './sidebar';

export default function DashboardLayout({ children }: { children: React.ReactNode }) {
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

- [ ] **Step 3: Start dev server and verify shell renders**

```bash
cd apps/dashboard/web && npm run dev
```

Open `http://localhost:3000`. You should be redirected to `/login` (dark background, black page). Log in → redirects to `/projects` (sidebar visible, 404 on content area is fine at this stage).

- [ ] **Step 4: Commit**

```bash
git add apps/dashboard/web/app/\(dashboard\)/
git commit -m "feat: dark sidebar shell layout"
```

---

### Task 4: Projects API

**Files:**
- Create: `apps/dashboard/api/projects.py`
- Modify: `apps/dashboard/api/main.py`
- Create: `tests/integration/test_projects_endpoint.py`

- [ ] **Step 1: Write the failing tests**

Create `tests/integration/test_projects_endpoint.py`:

```python
from datetime import datetime, timezone
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient

from shared.db.models import Project


@pytest.fixture
async def client(monkeypatch, tmp_path):
    monkeypatch.setenv("DASHBOARD_AUTH_TOKEN", "secret")
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    from shared.config import get_settings
    get_settings.cache_clear()
    from apps.dashboard.api.main import app
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c
    get_settings.cache_clear()


@pytest.fixture
async def seed_project(session):
    slug = f"proj-{uuid4().hex[:6]}"
    p = Project(slug=slug, display_name="Test", status="active",
                channels_active=["x"], target_url="https://test.com")
    session.add(p)
    await session.commit()
    return p


async def test_list_projects_returns_project(client, seed_project):
    r = await client.get("/api/projects", headers={"Authorization": "Bearer secret"})
    assert r.status_code == 200
    data = r.json()
    slugs = [p["slug"] for p in data["projects"]]
    assert seed_project.slug in slugs


async def test_list_projects_requires_auth(client):
    r = await client.get("/api/projects")
    assert r.status_code == 401


async def test_create_project_success(client, tmp_path):
    slug = f"new-{uuid4().hex[:6]}"
    r = await client.post(
        "/api/projects",
        json={
            "slug": slug,
            "display_name": "New Project",
            "one_liner": "A test project",
            "target_url": "https://new.com",
            "channels_active": ["x"],
        },
        headers={"Authorization": "Bearer secret"},
    )
    assert r.status_code == 200
    assert r.json()["ok"] is True
    assert (tmp_path / slug / "marketer.md").exists()


async def test_create_project_duplicate_slug_returns_409(client, seed_project):
    r = await client.post(
        "/api/projects",
        json={
            "slug": seed_project.slug,
            "display_name": "Dupe",
            "one_liner": "x",
            "channels_active": ["x"],
        },
        headers={"Authorization": "Bearer secret"},
    )
    assert r.status_code == 409
```

- [ ] **Step 2: Run tests to confirm they fail**

```bash
uv run pytest tests/integration/test_projects_endpoint.py -v
```

Expected: `FAILED` with `ImportError` or `404` — the router doesn't exist yet.

- [ ] **Step 3: Implement the projects router**

Create `apps/dashboard/api/projects.py`:

```python
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.dashboard.api.auth import require_bearer
from shared.config import get_settings
from shared.db.models import AgentRun, Draft, Project
from shared.db.session import _get_factory

router = APIRouter(prefix="/api/projects", dependencies=[Depends(require_bearer)])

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
async def list_projects() -> dict:
    async with _get_factory()() as session:
        projects = (await session.execute(select(Project))).scalars().all()
        result = []
        for p in projects:
            pending = (await session.execute(
                select(func.count()).where(Draft.project_id == p.id, Draft.status == "pending")
            )).scalar_one()
            published = (await session.execute(
                select(func.count()).where(Draft.project_id == p.id, Draft.status == "published")
            )).scalar_one()
            last_run = (await session.execute(
                select(func.max(AgentRun.started_at)).where(AgentRun.project_id == p.id)
            )).scalar_one()
            result.append({
                "slug": p.slug,
                "display_name": p.display_name,
                "status": p.status,
                "channels_active": p.channels_active,
                "target_url": p.target_url,
                "pending_count": pending,
                "published_count": published,
                "last_run_at": last_run.isoformat() if last_run else None,
            })
        return {"projects": result}


@router.post("")
async def create_project(body: CreateProjectBody) -> dict:
    async with _get_factory()() as session:
        existing = (await session.execute(
            select(Project).where(Project.slug == body.slug)
        )).scalar_one_or_none()
        if existing:
            raise HTTPException(409, f"project {body.slug!r} already exists")
        p = Project(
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

- [ ] **Step 4: Register the router in main.py**

Replace `apps/dashboard/api/main.py` with:

```python
from fastapi import FastAPI

from apps.dashboard.api.analytics_router import router as analytics_router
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


app.include_router(projects_router)
app.include_router(drafts_router)
app.include_router(memory_router)
app.include_router(analytics_router)
app.include_router(runs_router)
app.include_router(onboarding_router)
app.include_router(shortener_router)
```

Note: The other routers (`analytics_router`, `memory`, `runs`, `onboarding`) don't exist yet — the app won't start until all tasks are done. For now, comment out the imports you haven't created yet, then uncomment as you build each one. Alternatively complete all API tasks before running the server.

- [ ] **Step 5: Run the tests**

```bash
uv run pytest tests/integration/test_projects_endpoint.py -v
```

Expected: All 4 tests pass.

- [ ] **Step 6: Commit**

```bash
git add apps/dashboard/api/projects.py apps/dashboard/api/main.py tests/integration/test_projects_endpoint.py
git commit -m "feat: projects list + create API endpoints"
```

---

### Task 5: Projects list page + extend lib/api.ts

**Files:**
- Modify: `apps/dashboard/web/lib/api.ts`
- Create: `apps/dashboard/web/app/(dashboard)/projects/page.tsx`

- [ ] **Step 1: Extend lib/api.ts with all new API methods**

Replace `apps/dashboard/web/lib/api.ts` with the full extended version:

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
  setToken(token: string) {
    localStorage.setItem('dashboard_token', token);
  },
  hasToken(): boolean {
    return getToken() !== null;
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

- [ ] **Step 2: Create the projects list page**

Create `apps/dashboard/web/app/(dashboard)/projects/page.tsx`:

```tsx
'use client';
import { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import Link from 'next/link';
import { api, type ProjectSummary } from '@/lib/api';

function timeAgo(iso: string | null): string {
  if (!iso) return 'never';
  const diff = Date.now() - new Date(iso).getTime();
  const h = Math.floor(diff / 3600000);
  if (h < 1) return 'just now';
  if (h < 24) return `${h}h ago`;
  return `${Math.floor(h / 24)}d ago`;
}

const STATUS_STYLE: Record<string, string> = {
  active: 'bg-green-950 border border-green-900 text-green-400',
  paused: 'bg-yellow-950 border border-yellow-900 text-yellow-400',
  archived: 'bg-[#1a1a1a] border border-[#2a2a2a] text-[#666]',
};

export default function ProjectsPage() {
  const router = useRouter();
  const [projects, setProjects] = useState<ProjectSummary[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!api.hasToken()) { router.push('/login'); return; }
    api.listProjects().then(r => setProjects(r.projects)).finally(() => setLoading(false));
  }, []);

  if (loading) return <div className="p-8 text-[#555] text-sm">Loading…</div>;

  return (
    <div className="p-8">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-[18px] font-semibold text-white">Projects</h1>
          <p className="text-[12px] text-[#555] mt-1">
            {projects.filter(p => p.status === 'active').length} active
          </p>
        </div>
        <Link
          href="/onboarding/new"
          className="flex items-center gap-1.5 bg-blue-500 text-white text-[12px] font-medium px-3.5 py-1.5 rounded-md hover:bg-blue-600 transition-colors"
        >
          <svg width="11" height="11" viewBox="0 0 11 11" fill="none">
            <path d="M5.5 1v9M1 5.5h9" stroke="white" strokeWidth="1.5" strokeLinecap="round"/>
          </svg>
          New project
        </Link>
      </div>

      <div className="grid grid-cols-2 gap-3">
        {projects.map(p => (
          <div key={p.slug} className="bg-[#111] border border-[#1f1f1f] rounded-xl p-[18px]">
            <div className="flex items-start justify-between mb-3">
              <div className="flex items-center gap-2.5">
                <div className="w-8 h-8 bg-blue-500 rounded-lg flex items-center justify-center text-[12px] font-bold text-white flex-shrink-0">
                  {p.slug[0].toUpperCase()}
                </div>
                <div>
                  <div className="text-[13px] font-semibold text-white">{p.display_name}</div>
                  <div className="text-[10px] text-[#555] mt-0.5">
                    {p.channels_active.map(c => c.toUpperCase()).join(' · ')}
                  </div>
                </div>
              </div>
              <span className={`text-[9px] rounded px-2 py-0.5 ${STATUS_STYLE[p.status] ?? STATUS_STYLE.archived}`}>
                {p.status}
              </span>
            </div>

            <div className="flex gap-2 mb-4">
              {[
                { label: 'pending', value: p.pending_count },
                { label: 'published', value: p.published_count },
                { label: 'last run', value: timeAgo(p.last_run_at) },
              ].map(stat => (
                <div key={stat.label} className="bg-[#0d0d0d] border border-[#1a1a1a] rounded-md px-2.5 py-1.5 text-center flex-1">
                  <div className="text-[14px] font-semibold text-white">{stat.value}</div>
                  <div className="text-[9px] text-[#555] mt-0.5">{stat.label}</div>
                </div>
              ))}
            </div>

            <Link href={`/projects/${p.slug}/queue`} className="text-[11px] text-blue-400 hover:text-blue-300">
              Open →
            </Link>
          </div>
        ))}

        {/* Add new slot */}
        <Link
          href="/onboarding/new"
          className="bg-[#0d0d0d] border border-dashed border-[#1f1f1f] rounded-xl p-[18px] flex flex-col items-center justify-center gap-2 hover:border-[#333] transition-colors cursor-pointer"
        >
          <svg width="24" height="24" viewBox="0 0 24 24" fill="none">
            <path d="M12 4v16M4 12h16" stroke="#2a2a2a" strokeWidth="1.5" strokeLinecap="round"/>
          </svg>
          <span className="text-[12px] text-[#333]">Add project</span>
        </Link>
      </div>

      {projects.length === 0 && (
        <p className="text-[#555] text-sm text-center mt-12">No projects yet.</p>
      )}
    </div>
  );
}
```

- [ ] **Step 3: Verify in browser**

With the dev server running and API server running (`uv run uvicorn apps.dashboard.api.main:app --reload --port 8000`), open `http://localhost:3000/projects`. You should see the kbtu-bot project card.

- [ ] **Step 4: Commit**

```bash
git add apps/dashboard/web/lib/api.ts apps/dashboard/web/app/\(dashboard\)/projects/page.tsx
git commit -m "feat: projects list page + extend api client"
```

---

### Task 6: Queue page redesign + move

**Files:**
- Create: `apps/dashboard/web/app/(dashboard)/projects/[slug]/queue/page.tsx`
- Delete (after creating new file): `apps/dashboard/web/app/projects/[slug]/queue/page.tsx`

- [ ] **Step 1: Create the redesigned queue page in the new location**

Create `apps/dashboard/web/app/(dashboard)/projects/[slug]/queue/page.tsx`:

```tsx
'use client';
import { useEffect, useState } from 'react';
import { useParams, useRouter } from 'next/navigation';
import { api, type Draft } from '@/lib/api';

export default function QueuePage() {
  const { slug } = useParams<{ slug: string }>();
  const router = useRouter();
  const [drafts, setDrafts] = useState<Draft[]>([]);
  const [loading, setLoading] = useState(true);
  const [expanded, setExpanded] = useState<Set<string>>(new Set());
  const [edited, setEdited] = useState<Record<string, string>>({});
  const [rejecting, setRejecting] = useState<string | null>(null);
  const [rejectReason, setRejectReason] = useState('');

  useEffect(() => {
    if (!api.hasToken()) { router.push('/login'); return; }
    refresh();
  }, [slug]);

  async function refresh() {
    setLoading(true);
    try {
      const r = await api.listDrafts(slug);
      setDrafts(r.drafts);
      setExpanded(new Set(r.drafts.length > 0 ? [r.drafts[0].id] : []));
    } finally {
      setLoading(false);
    }
  }

  async function handleApprove(d: Draft) {
    const editedBody = edited[d.id];
    const editedContent = editedBody !== undefined && editedBody !== d.content.body
      ? { body: editedBody } : undefined;
    await api.approve(slug, d.id, editedContent);
    await refresh();
  }

  async function handleReject(d: Draft) {
    if (!rejectReason.trim()) return;
    await api.reject(slug, d.id, rejectReason.trim());
    setRejecting(null);
    setRejectReason('');
    await refresh();
  }

  async function handleTriggerRun() {
    await api.triggerRun(slug);
    await refresh();
  }

  function toggleExpand(id: string) {
    setExpanded(prev => {
      const next = new Set(prev);
      next.has(id) ? next.delete(id) : next.add(id);
      return next;
    });
  }

  if (loading) return <div className="p-8 text-[#555] text-sm">Loading…</div>;

  return (
    <div className="p-8">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-[18px] font-semibold text-white">Pending Drafts</h1>
          <p className="text-[12px] text-[#555] mt-1">
            {drafts.length} draft{drafts.length !== 1 ? 's' : ''} waiting for review
          </p>
        </div>
        <button
          onClick={handleTriggerRun}
          className="flex items-center gap-1.5 bg-[#1a1a1a] border border-[#2a2a2a] text-[#ccc] text-[12px] px-3.5 py-1.5 rounded-md hover:border-[#444] transition-colors"
        >
          <svg width="11" height="11" viewBox="0 0 11 11" fill="none">
            <polygon points="2,1 10,5.5 2,10" fill="#ccc"/>
          </svg>
          Run agent now
        </button>
      </div>

      <div className="space-y-3">
        {drafts.map(d => {
          const isOpen = expanded.has(d.id);
          const body = edited[d.id] ?? d.content.body;

          return (
            <div key={d.id} className="bg-[#111] border border-[#1f1f1f] rounded-xl overflow-hidden">
              {/* Header row — always visible */}
              <div
                className="flex items-center gap-2 px-[18px] py-3.5 cursor-pointer"
                onClick={() => toggleExpand(d.id)}
              >
                <span className="bg-[#1a1a1a] border border-[#252525] rounded px-2 py-0.5 text-[10px] text-[#888] tracking-wide">
                  {d.channel.toUpperCase()}
                </span>
                <span className="text-[12px] text-[#666]">{d.topic}</span>
                {d.hypothesis_tag && (
                  <span className="ml-auto bg-[#1a1a1a] rounded px-2 py-0.5 text-[9px] text-[#555]">
                    {d.hypothesis_tag}
                  </span>
                )}
                <svg
                  width="12" height="12" viewBox="0 0 12 12" fill="none"
                  className={`${d.hypothesis_tag ? '' : 'ml-auto'} transition-transform ${isOpen ? 'rotate-180' : ''}`}
                >
                  <path d="M2 4l4 4 4-4" stroke="#444" strokeWidth="1.2" strokeLinecap="round"/>
                </svg>
              </div>

              {/* Expanded body */}
              {isOpen && (
                <div className="px-[18px] pb-[18px]">
                  <textarea
                    className="w-full bg-[#0d0d0d] border border-[#1a1a1a] rounded-md p-3 text-[12px] text-[#ccc] leading-relaxed resize-none outline-none font-mono focus:border-[#333]"
                    rows={4}
                    value={body}
                    onChange={e => setEdited(p => ({ ...p, [d.id]: e.target.value }))}
                  />
                  <div className="flex items-center justify-between mt-2">
                    <span className="text-[10px] text-[#444]">{body.length} chars</span>
                    <div className="flex gap-2">
                      {rejecting === d.id ? (
                        <>
                          <input
                            autoFocus
                            placeholder="Reason for rejection…"
                            value={rejectReason}
                            onChange={e => setRejectReason(e.target.value)}
                            onKeyDown={e => e.key === 'Enter' && handleReject(d)}
                            className="bg-[#1a1a1a] border border-[#2a2a2a] rounded-md px-3 py-1.5 text-[11px] text-[#ccc] outline-none w-52"
                          />
                          <button
                            onClick={() => handleReject(d)}
                            className="bg-red-900 border border-red-800 text-red-300 rounded-md px-3 py-1.5 text-[11px]"
                          >
                            Confirm reject
                          </button>
                          <button
                            onClick={() => { setRejecting(null); setRejectReason(''); }}
                            className="text-[#555] text-[11px] px-2"
                          >
                            Cancel
                          </button>
                        </>
                      ) : (
                        <>
                          <button
                            onClick={() => setRejecting(d.id)}
                            className="bg-[#1a1a1a] border border-[#2a2a2a] text-[#888] rounded-md px-3.5 py-1.5 text-[11px] hover:border-[#444]"
                          >
                            Reject
                          </button>
                          <button
                            onClick={() => handleApprove(d)}
                            className="bg-blue-500 text-white rounded-md px-4 py-1.5 text-[11px] font-medium hover:bg-blue-600"
                          >
                            Approve & Publish
                          </button>
                        </>
                      )}
                    </div>
                  </div>
                </div>
              )}
            </div>
          );
        })}

        {drafts.length === 0 && (
          <div className="text-center py-16 text-[#444] text-sm">No pending drafts.</div>
        )}
      </div>
    </div>
  );
}
```

- [ ] **Step 2: Delete the old queue page**

```bash
rm apps/dashboard/web/app/projects/[slug]/queue/page.tsx
rmdir apps/dashboard/web/app/projects/[slug]/queue
rmdir apps/dashboard/web/app/projects/[slug]
rmdir apps/dashboard/web/app/projects
```

- [ ] **Step 3: Verify queue page in browser**

Navigate to `http://localhost:3000/projects/kbtu-bot/queue`. Cards should be dark, expand on click, show inline reject input.

- [ ] **Step 4: Commit**

```bash
git add apps/dashboard/web/app/\(dashboard\)/projects/
git commit -m "feat: redesign queue page + move to dashboard shell"
```

---

### Task 7: Memory API + page

**Files:**
- Create: `apps/dashboard/api/memory.py`
- Create: `tests/integration/test_memory_endpoint.py`
- Create: `apps/dashboard/web/app/(dashboard)/projects/[slug]/memory/page.tsx`

- [ ] **Step 1: Write failing tests**

Create `tests/integration/test_memory_endpoint.py`:

```python
import pytest
from httpx import ASGITransport, AsyncClient

from shared.db.models import Project


@pytest.fixture
async def client(monkeypatch, tmp_path):
    monkeypatch.setenv("DASHBOARD_AUTH_TOKEN", "secret")
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    from shared.config import get_settings
    get_settings.cache_clear()
    # pre-create a project directory with marketer.md
    proj_dir = tmp_path / "mem-proj"
    proj_dir.mkdir()
    (proj_dir / "marketer.md").write_text(
        "# Marketer Memory: mem-proj\n\n## Brand & Voice\n- Tone: casual\n"
    )
    from apps.dashboard.api.main import app
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c
    get_settings.cache_clear()


# Memory endpoint only reads/writes files — no DB lookup required.
async def test_get_memory_returns_content(client):
    r = await client.get("/api/projects/mem-proj/memory",
                         headers={"Authorization": "Bearer secret"})
    assert r.status_code == 200
    data = r.json()
    assert "Brand & Voice" in data["content"]


async def test_put_memory_writes_file(client, tmp_path):
    new_content = "# Marketer Memory: mem-proj\n\n## Brand & Voice\n- Tone: formal\n"
    r = await client.put(
        "/api/projects/mem-proj/memory",
        json={"content": new_content},
        headers={"Authorization": "Bearer secret"},
    )
    assert r.status_code == 200
    assert r.json()["ok"] is True
    assert (tmp_path / "mem-proj" / "marketer.md").read_text() == new_content


async def test_get_memory_404_for_missing_file(client):
    r = await client.get("/api/projects/no-such/memory",
                         headers={"Authorization": "Bearer secret"})
    assert r.status_code == 404
```

- [ ] **Step 2: Run tests to confirm failure**

```bash
uv run pytest tests/integration/test_memory_endpoint.py -v
```

Expected: `FAILED` — router doesn't exist.

- [ ] **Step 3: Implement memory router**

Create `apps/dashboard/api/memory.py`:

```python
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from apps.dashboard.api.auth import require_bearer
from shared.config import get_settings

router = APIRouter(prefix="/api/projects", dependencies=[Depends(require_bearer)])


class SaveMemoryBody(BaseModel):
    content: str


def _marketer_path(slug: str) -> Path:
    return get_settings().data_dir / slug / "marketer.md"


@router.get("/{slug}/memory")
async def get_memory(slug: str) -> dict:
    path = _marketer_path(slug)
    if not path.exists():
        raise HTTPException(404, f"marketer.md not found for project {slug!r}")
    content = path.read_text(encoding="utf-8")
    updated_at = path.stat().st_mtime
    import datetime
    updated_iso = datetime.datetime.fromtimestamp(updated_at, tz=datetime.timezone.utc).isoformat()
    return {"content": content, "updated_at": updated_iso}


@router.put("/{slug}/memory")
async def save_memory(slug: str, body: SaveMemoryBody) -> dict:
    path = _marketer_path(slug)
    if not path.parent.exists():
        raise HTTPException(404, f"project directory not found for {slug!r}")
    path.write_text(body.content, encoding="utf-8")
    return {"ok": True}
```

- [ ] **Step 4: Run tests — confirm pass**

```bash
uv run pytest tests/integration/test_memory_endpoint.py -v
```

Expected: All 3 tests pass.

- [ ] **Step 5: Create the memory editor page**

Create `apps/dashboard/web/app/(dashboard)/projects/[slug]/memory/page.tsx`:

```tsx
'use client';
import { useEffect, useRef, useState } from 'react';
import { useParams, useRouter } from 'next/navigation';
import { api } from '@/lib/api';

function timeAgo(iso: string): string {
  const diff = Date.now() - new Date(iso).getTime();
  const h = Math.floor(diff / 3600000);
  if (h < 1) return 'just now';
  if (h < 24) return `${h}h ago`;
  return `${Math.floor(h / 24)}d ago`;
}

export default function MemoryPage() {
  const { slug } = useParams<{ slug: string }>();
  const router = useRouter();
  const [content, setContent] = useState('');
  const [savedContent, setSavedContent] = useState('');
  const [updatedAt, setUpdatedAt] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  const isDirty = content !== savedContent;

  useEffect(() => {
    if (!api.hasToken()) { router.push('/login'); return; }
    api.getMemory(slug).then(r => {
      setContent(r.content);
      setSavedContent(r.content);
      setUpdatedAt(r.updated_at);
    }).finally(() => setLoading(false));
  }, [slug]);

  useEffect(() => {
    function handleKeyDown(e: KeyboardEvent) {
      if ((e.metaKey || e.ctrlKey) && e.key === 's') {
        e.preventDefault();
        if (isDirty) save();
      }
    }
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isDirty, content]);

  async function save() {
    setSaving(true);
    try {
      await api.saveMemory(slug, content);
      setSavedContent(content);
      setUpdatedAt(new Date().toISOString());
    } finally {
      setSaving(false);
    }
  }

  function discard() {
    setContent(savedContent);
  }

  if (loading) return <div className="p-8 text-[#555] text-sm">Loading…</div>;

  return (
    <div className="p-8 flex flex-col h-full">
      <div className="flex items-center justify-between mb-5">
        <div>
          <h1 className="text-[18px] font-semibold text-white">Memory</h1>
          <p className="text-[12px] text-[#555] mt-1">
            marketer.md{updatedAt ? ` — last edited ${timeAgo(updatedAt)}` : ''}
          </p>
        </div>
        <div className="flex gap-2">
          <button
            onClick={discard}
            disabled={!isDirty}
            className="bg-[#1a1a1a] border border-[#2a2a2a] text-[#888] rounded-md px-3.5 py-1.5 text-[12px] disabled:opacity-30"
          >
            Discard
          </button>
          <button
            onClick={save}
            disabled={!isDirty || saving}
            className="bg-blue-500 text-white rounded-md px-3.5 py-1.5 text-[12px] font-medium hover:bg-blue-600 disabled:opacity-40"
          >
            {saving ? 'Saving…' : 'Save'}
          </button>
        </div>
      </div>

      <div className="bg-[#0d0d0d] border border-[#1a1a1a] rounded-lg overflow-hidden flex-1 flex flex-col">
        <div className="px-3 py-1.5 border-b border-[#1a1a1a]">
          <span className="text-[9px] text-[#444] font-mono">marketer.md</span>
        </div>
        <textarea
          ref={textareaRef}
          className="flex-1 bg-transparent border-none outline-none p-4 text-[11px] text-[#ccc] leading-[1.7] resize-none font-mono w-full"
          value={content}
          onChange={e => setContent(e.target.value)}
          spellCheck={false}
        />
      </div>

      <div className="flex justify-between mt-2">
        <span className="text-[10px] text-[#444]">{isDirty ? 'Unsaved changes' : 'Saved'}</span>
        <span className="text-[10px] text-[#333]">⌘S to save</span>
      </div>
    </div>
  );
}
```

- [ ] **Step 6: Commit**

```bash
git add apps/dashboard/api/memory.py tests/integration/test_memory_endpoint.py apps/dashboard/web/app/\(dashboard\)/projects/\[slug\]/memory/
git commit -m "feat: memory read/write API + editor page"
```

---

### Task 8: Analytics API + page

**Files:**
- Create: `apps/dashboard/api/analytics_router.py`
- Create: `apps/dashboard/web/app/(dashboard)/projects/[slug]/analytics/page.tsx`
- Create (partial): `tests/integration/test_analytics_runs_endpoint.py`

- [ ] **Step 1: Write failing test for analytics**

Create `tests/integration/test_analytics_runs_endpoint.py`:

```python
from datetime import datetime, timezone
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient

from shared.db.models import AgentRun, Click, Draft, Project, UtmLink


@pytest.fixture
async def client(monkeypatch, tmp_path):
    monkeypatch.setenv("DASHBOARD_AUTH_TOKEN", "secret")
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    from shared.config import get_settings
    get_settings.cache_clear()
    from apps.dashboard.api.main import app
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c
    get_settings.cache_clear()


@pytest.fixture
async def analytics_seed(session):
    p = Project(slug=f"an-{uuid4().hex[:6]}", display_name="A", status="active",
                channels_active=["x"], target_url="")
    session.add(p)
    await session.flush()
    r = AgentRun(project_id=p.id, agent_type="marketer", trigger="cron",
                 status="success", started_at=datetime.now(timezone.utc),
                 finished_at=datetime.now(timezone.utc), cost_usd="0.04")
    session.add(r)
    await session.flush()
    d1 = Draft(project_id=p.id, run_id=r.id, channel="x",
               status="published", topic="t1", content={"body": "x"})
    d2 = Draft(project_id=p.id, run_id=r.id, channel="x",
               status="rejected", topic="t2", content={"body": "y"})
    session.add_all([d1, d2])
    await session.flush()
    utm = UtmLink(project_id=p.id, draft_id=d1.id,
                  short_code=uuid4().hex[:8], target_url="https://t.com")
    session.add(utm)
    await session.flush()
    c1 = Click(utm_link_id=utm.id)
    c2 = Click(utm_link_id=utm.id)
    session.add_all([c1, c2])
    await session.commit()
    return p


async def test_analytics_returns_correct_stats(client, analytics_seed):
    r = await client.get(f"/api/projects/{analytics_seed.slug}/analytics",
                         headers={"Authorization": "Bearer secret"})
    assert r.status_code == 200
    data = r.json()
    assert data["total_clicks"] == 2
    assert data["approve_rate"] == 0.5  # 1 published, 1 rejected → 50%
    assert len(data["drafts_by_clicks"]) == 1
    assert data["drafts_by_clicks"][0]["clicks"] == 2
```

- [ ] **Step 2: Run to confirm failure**

```bash
uv run pytest tests/integration/test_analytics_runs_endpoint.py::test_analytics_returns_correct_stats -v
```

Expected: `FAILED`.

- [ ] **Step 3: Implement analytics router**

Create `apps/dashboard/api/analytics_router.py`:

```python
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.dashboard.api.auth import require_bearer
from shared.db.models import Click, Draft, Project, UtmLink
from shared.db.session import _get_factory

router = APIRouter(prefix="/api/projects", dependencies=[Depends(require_bearer)])


@router.get("/{slug}/analytics")
async def get_analytics(slug: str) -> dict:
    async with _get_factory()() as session:
        proj = (await session.execute(
            select(Project).where(Project.slug == slug)
        )).scalar_one_or_none()
        if proj is None:
            raise HTTPException(404, f"project {slug!r} not found")

        # Total clicks
        total_clicks = (await session.execute(
            select(func.count(Click.id))
            .join(UtmLink, Click.utm_link_id == UtmLink.id)
            .where(UtmLink.project_id == proj.id)
        )).scalar_one()

        # Approve rate: published / (published + rejected)
        decided = (await session.execute(
            select(Draft.status, func.count().label("cnt"))
            .where(Draft.project_id == proj.id, Draft.status.in_(["published", "rejected"]))
            .group_by(Draft.status)
        )).all()
        decided_map = {row.status: row.cnt for row in decided}
        published = decided_map.get("published", 0)
        rejected = decided_map.get("rejected", 0)
        total_decided = published + rejected
        approve_rate = round(published / total_decided, 4) if total_decided > 0 else 0.0

        # Avg cost per run (last 5)
        from shared.db.models import AgentRun
        costs = (await session.execute(
            select(AgentRun.cost_usd)
            .where(AgentRun.project_id == proj.id, AgentRun.cost_usd.isnot(None))
            .order_by(AgentRun.started_at.desc())
            .limit(5)
        )).scalars().all()
        avg_cost = float(sum(costs) / len(costs)) if costs else None

        # Per-draft click counts (published drafts only)
        click_rows = (await session.execute(
            select(Draft.id, Draft.topic, Draft.channel, func.count(Click.id).label("clicks"))
            .join(UtmLink, UtmLink.draft_id == Draft.id, isouter=True)
            .join(Click, Click.utm_link_id == UtmLink.id, isouter=True)
            .where(Draft.project_id == proj.id, Draft.status == "published")
            .group_by(Draft.id, Draft.topic, Draft.channel)
            .order_by(func.count(Click.id).desc())
        )).all()

        return {
            "total_clicks": total_clicks,
            "approve_rate": approve_rate,
            "avg_cost_usd": avg_cost,
            "drafts_by_clicks": [
                {"draft_id": str(row.id), "topic": row.topic, "channel": row.channel, "clicks": row.clicks}
                for row in click_rows
            ],
        }
```

- [ ] **Step 4: Run test — confirm pass**

```bash
uv run pytest tests/integration/test_analytics_runs_endpoint.py::test_analytics_returns_correct_stats -v
```

Expected: PASS.

- [ ] **Step 5: Create analytics page**

Create `apps/dashboard/web/app/(dashboard)/projects/[slug]/analytics/page.tsx`:

```tsx
'use client';
import { useEffect, useState } from 'react';
import { useParams, useRouter } from 'next/navigation';
import { api, type AnalyticsData } from '@/lib/api';

export default function AnalyticsPage() {
  const { slug } = useParams<{ slug: string }>();
  const router = useRouter();
  const [data, setData] = useState<AnalyticsData | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!api.hasToken()) { router.push('/login'); return; }
    api.getAnalytics(slug).then(setData).finally(() => setLoading(false));
  }, [slug]);

  if (loading) return <div className="p-8 text-[#555] text-sm">Loading…</div>;
  if (!data) return <div className="p-8 text-[#555] text-sm">No analytics data.</div>;

  const maxClicks = Math.max(...data.drafts_by_clicks.map(d => d.clicks), 1);

  return (
    <div className="p-8">
      <h1 className="text-[18px] font-semibold text-white mb-6">Analytics</h1>

      <div className="grid grid-cols-3 gap-3 mb-6">
        {[
          { label: 'Total clicks', value: data.total_clicks },
          { label: 'Approve rate', value: `${Math.round(data.approve_rate * 100)}%` },
          { label: 'Avg cost / run', value: data.avg_cost_usd != null ? `$${data.avg_cost_usd.toFixed(3)}` : '—' },
        ].map(stat => (
          <div key={stat.label} className="bg-[#111] border border-[#1f1f1f] rounded-xl p-4">
            <p className="text-[11px] text-[#555] mb-2">{stat.label}</p>
            <p className="text-[24px] font-bold text-white">{stat.value}</p>
          </div>
        ))}
      </div>

      {data.drafts_by_clicks.length > 0 && (
        <div className="bg-[#111] border border-[#1f1f1f] rounded-xl p-4">
          <p className="text-[11px] text-[#666] mb-4">Clicks by post</p>
          <div className="space-y-3">
            {data.drafts_by_clicks.map(d => (
              <div key={d.draft_id} className="flex items-center gap-3">
                <span className="text-[10px] text-[#888] w-32 overflow-hidden text-ellipsis whitespace-nowrap flex-shrink-0">
                  {d.topic}
                </span>
                <div className="flex-1 bg-[#1a1a1a] rounded h-1.5 overflow-hidden">
                  <div
                    className="h-full bg-blue-500 rounded"
                    style={{ width: `${(d.clicks / maxClicks) * 100}%` }}
                  />
                </div>
                <span className="text-[10px] text-[#aaa] w-6 text-right flex-shrink-0">{d.clicks}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {data.drafts_by_clicks.length === 0 && (
        <p className="text-[#444] text-sm">No published drafts with UTM links yet.</p>
      )}
    </div>
  );
}
```

- [ ] **Step 6: Commit**

```bash
git add apps/dashboard/api/analytics_router.py tests/integration/test_analytics_runs_endpoint.py apps/dashboard/web/app/\(dashboard\)/projects/\[slug\]/analytics/
git commit -m "feat: analytics API + page"
```

---

### Task 9: Runs API + page

**Files:**
- Create: `apps/dashboard/api/runs.py`
- Add tests to: `tests/integration/test_analytics_runs_endpoint.py`
- Create: `apps/dashboard/web/app/(dashboard)/projects/[slug]/runs/page.tsx`

- [ ] **Step 1: Write failing tests for runs**

Append to `tests/integration/test_analytics_runs_endpoint.py`:

```python
async def test_list_runs_returns_runs(client, analytics_seed):
    r = await client.get(f"/api/projects/{analytics_seed.slug}/runs",
                         headers={"Authorization": "Bearer secret"})
    assert r.status_code == 200
    data = r.json()
    assert len(data["runs"]) == 1
    run = data["runs"][0]
    assert run["status"] == "success"
    assert run["trigger"] == "cron"
    assert run["cost_usd"] == "0.0400"
```

- [ ] **Step 2: Run to confirm failure**

```bash
uv run pytest tests/integration/test_analytics_runs_endpoint.py::test_list_runs_returns_runs -v
```

Expected: `FAILED`.

- [ ] **Step 3: Implement runs router**

Create `apps/dashboard/api/runs.py`:

```python
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.dashboard.api.auth import require_bearer
from shared.db.models import AgentRun, Draft, Project
from shared.db.session import _get_factory

router = APIRouter(prefix="/api/projects", dependencies=[Depends(require_bearer)])


@router.get("/{slug}/runs")
async def list_runs(slug: str) -> dict:
    async with _get_factory()() as session:
        proj = (await session.execute(
            select(Project).where(Project.slug == slug)
        )).scalar_one_or_none()
        if proj is None:
            raise HTTPException(404, f"project {slug!r} not found")

        runs = (await session.execute(
            select(AgentRun)
            .where(AgentRun.project_id == proj.id)
            .order_by(AgentRun.started_at.desc())
            .limit(50)
        )).scalars().all()

        result = []
        for run in runs:
            draft_count = (await session.execute(
                select(Draft).where(Draft.run_id == run.id)
            )).scalars().all()
            duration_s = None
            if run.finished_at and run.started_at:
                duration_s = int((run.finished_at - run.started_at).total_seconds())
            result.append({
                "id": str(run.id),
                "trigger": run.trigger,
                "status": run.status,
                "started_at": run.started_at.isoformat(),
                "finished_at": run.finished_at.isoformat() if run.finished_at else None,
                "duration_s": duration_s,
                "error": run.error,
                "cost_usd": str(run.cost_usd) if run.cost_usd is not None else None,
                "draft_count": len(draft_count),
            })
        return {"runs": result}


@router.post("/{slug}/runs")
async def trigger_run(slug: str, bg: BackgroundTasks) -> dict:
    from uuid import uuid4
    from apps.worker.graphs.marketer import run_marketer_for_project
    async with _get_factory()() as session:
        proj = (await session.execute(
            select(Project).where(Project.slug == slug)
        )).scalar_one_or_none()
        if proj is None:
            raise HTTPException(404, f"project {slug!r} not found")
        target_url = proj.target_url or f"https://{slug}.example.com"

    async def _run():
        await run_marketer_for_project(project_slug=slug, target_url=target_url)

    bg.add_task(_run)
    return {"ok": True}
```

- [ ] **Step 4: Run tests — confirm pass**

```bash
uv run pytest tests/integration/test_analytics_runs_endpoint.py -v
```

Expected: All tests pass.

- [ ] **Step 5: Create runs page**

Create `apps/dashboard/web/app/(dashboard)/projects/[slug]/runs/page.tsx`:

```tsx
'use client';
import { useEffect, useState } from 'react';
import { useParams, useRouter } from 'next/navigation';
import { api, type AgentRunSummary } from '@/lib/api';

const STATUS_DOT: Record<string, string> = {
  success: 'bg-green-400',
  failed: 'bg-red-400',
  running: 'bg-yellow-400',
};

export default function RunsPage() {
  const { slug } = useParams<{ slug: string }>();
  const router = useRouter();
  const [runs, setRuns] = useState<AgentRunSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [expanded, setExpanded] = useState<Set<string>>(new Set());

  useEffect(() => {
    if (!api.hasToken()) { router.push('/login'); return; }
    api.listRuns(slug).then(r => setRuns(r.runs)).finally(() => setLoading(false));
  }, [slug]);

  function toggleExpand(id: string) {
    setExpanded(prev => {
      const next = new Set(prev);
      next.has(id) ? next.delete(id) : next.add(id);
      return next;
    });
  }

  if (loading) return <div className="p-8 text-[#555] text-sm">Loading…</div>;

  return (
    <div className="p-8">
      <h1 className="text-[18px] font-semibold text-white mb-6">Runs</h1>

      <div className="space-y-2">
        {runs.map(run => {
          const isOpen = expanded.has(run.id);
          const label = run.draft_count > 0
            ? `${run.trigger} · ${run.draft_count} draft${run.draft_count !== 1 ? 's' : ''} created`
            : `${run.trigger} · ${run.status}`;
          const meta = [
            new Date(run.started_at).toLocaleString(),
            run.duration_s != null ? `${run.duration_s}s` : null,
            run.cost_usd != null ? `$${parseFloat(run.cost_usd).toFixed(3)}` : null,
          ].filter(Boolean).join(' · ');

          return (
            <div key={run.id} className="bg-[#111] border border-[#1f1f1f] rounded-lg overflow-hidden">
              <div
                className="flex items-center gap-3 px-4 py-3.5 cursor-pointer"
                onClick={() => (run.error || run.status === 'failed') && toggleExpand(run.id)}
              >
                <div className={`w-2 h-2 rounded-full flex-shrink-0 ${STATUS_DOT[run.status] ?? 'bg-[#444]'}`} />
                <div className="flex-1">
                  <div className="text-[12px] text-[#ddd]">{label}</div>
                  <div className="text-[10px] text-[#555] mt-0.5">{meta}</div>
                </div>
                {(run.error || run.status === 'failed') && (
                  <svg width="12" height="12" viewBox="0 0 12 12" fill="none"
                    className={`transition-transform ${isOpen ? 'rotate-180' : ''}`}>
                    <path d="M2 4l4 4 4-4" stroke="#444" strokeWidth="1.2" strokeLinecap="round"/>
                  </svg>
                )}
              </div>
              {isOpen && run.error && (
                <div className="px-4 pb-3">
                  <p className="text-[11px] text-red-400 font-mono bg-red-950/30 border border-red-900/40 rounded px-3 py-2">
                    {run.error}
                  </p>
                </div>
              )}
            </div>
          );
        })}

        {runs.length === 0 && (
          <p className="text-[#444] text-sm text-center py-12">No runs yet.</p>
        )}
      </div>
    </div>
  );
}
```

- [ ] **Step 6: Commit**

```bash
git add apps/dashboard/api/runs.py tests/integration/test_analytics_runs_endpoint.py apps/dashboard/web/app/\(dashboard\)/projects/\[slug\]/runs/
git commit -m "feat: runs list + trigger API + runs page"
```

---

### Task 10: Onboarding API

**Files:**
- Create: `apps/dashboard/api/onboarding.py`
- Create: `tests/integration/test_onboarding_endpoint.py`

- [ ] **Step 1: Write failing test**

Create `tests/integration/test_onboarding_endpoint.py`:

```python
import pytest
from httpx import ASGITransport, AsyncClient

from shared.db.models import Project


@pytest.fixture
async def client(monkeypatch, tmp_path):
    monkeypatch.setenv("DASHBOARD_AUTH_TOKEN", "secret")
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    from shared.config import get_settings
    get_settings.cache_clear()
    proj_dir = tmp_path / "wb-proj"
    proj_dir.mkdir()
    (proj_dir / "marketer.md").write_text("# Draft\n")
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
```

- [ ] **Step 2: Run to confirm failure**

```bash
uv run pytest tests/integration/test_onboarding_endpoint.py -v
```

Expected: `FAILED`.

- [ ] **Step 3: Implement onboarding router**

Create `apps/dashboard/api/onboarding.py`:

```python
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select

from apps.dashboard.api.auth import require_bearer
from shared.config import get_settings
from shared.db.models import Project
from shared.db.session import _get_factory

router = APIRouter(prefix="/api/projects", dependencies=[Depends(require_bearer)])


class ConfirmBody(BaseModel):
    content: str
    answers: dict[str, str] = {}


@router.post("/{slug}/onboarding/confirm")
async def confirm_onboarding(slug: str, body: ConfirmBody) -> dict:
    async with _get_factory()() as session:
        proj = (await session.execute(
            select(Project).where(Project.slug == slug)
        )).scalar_one_or_none()
        if proj is None:
            raise HTTPException(404, f"project {slug!r} not found")
        proj.status = "active"
        await session.commit()

    marketer_path = get_settings().data_dir / slug / "marketer.md"
    marketer_path.write_text(body.content, encoding="utf-8")

    return {"ok": True}
```

- [ ] **Step 4: Run tests — confirm pass**

```bash
uv run pytest tests/integration/test_onboarding_endpoint.py -v
```

Expected: All tests pass.

- [ ] **Step 5: Commit**

```bash
git add apps/dashboard/api/onboarding.py tests/integration/test_onboarding_endpoint.py
git commit -m "feat: onboarding confirm endpoint"
```

---

### Task 11: Onboarding wizard UI

**Files:**
- Create: `apps/dashboard/web/app/onboarding/new/page.tsx`
- Create: `apps/dashboard/web/app/onboarding/[slug]/page.tsx`

The interview step (step 3) uses 5 hardcoded questions collected in frontend state — no backend polling.

- [ ] **Step 1: Create the wizard entry point (step 1 — Basics)**

Create `apps/dashboard/web/app/onboarding/new/page.tsx`:

```tsx
'use client';
import { useState } from 'react';
import { useRouter } from 'next/navigation';
import { api } from '@/lib/api';

const CHANNELS = ['x', 'linkedin', 'email'] as const;

function ProgressBar({ step }: { step: number }) {
  const steps = ['Basics', 'Import', 'Interview', 'Confirm'];
  return (
    <div className="flex items-center gap-2 mb-8">
      {steps.map((label, i) => (
        <div key={label} className="flex items-center gap-2">
          <div className={`w-[22px] h-[22px] rounded-full flex items-center justify-center text-[10px] font-semibold
            ${i === step ? 'bg-blue-500 text-white' : i < step ? 'bg-green-600 text-white' : 'bg-[#1a1a1a] border border-[#2a2a2a] text-[#444]'}`}>
            {i < step ? '✓' : i + 1}
          </div>
          <span className={`text-[11px] ${i === step ? 'text-white' : 'text-[#444]'}`}>{label}</span>
          {i < steps.length - 1 && <div className="flex-1 h-px bg-[#1f1f1f] w-8" />}
        </div>
      ))}
    </div>
  );
}

export default function OnboardingNewPage() {
  const router = useRouter();
  const [slug, setSlug] = useState('');
  const [displayName, setDisplayName] = useState('');
  const [oneLiner, setOneLiner] = useState('');
  const [targetUrl, setTargetUrl] = useState('');
  const [channels, setChannels] = useState<string[]>(['x']);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  function toggleChannel(ch: string) {
    setChannels(prev =>
      prev.includes(ch) ? prev.filter(c => c !== ch) : [...prev, ch]
    );
  }

  async function handleNext() {
    if (!slug || !displayName || !oneLiner || channels.length === 0) {
      setError('Please fill in all required fields.');
      return;
    }
    setError('');
    setLoading(true);
    try {
      await api.createProject({ slug, display_name: displayName, one_liner: oneLiner, target_url: targetUrl || undefined, channels_active: channels });
      router.push(`/onboarding/${slug}`);
    } catch (e: any) {
      setError(e.message ?? 'Failed to create project.');
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-h-screen bg-[#0a0a0a] text-white flex items-start justify-center pt-16 px-4">
      <div className="w-full max-w-xl">
        <ProgressBar step={0} />
        <h2 className="text-[16px] font-semibold mb-1">New project</h2>
        <p className="text-[12px] text-[#555] mb-6">Basic info about the project</p>

        <div className="grid grid-cols-2 gap-3 mb-3">
          <Field label="Slug" required>
            <input value={slug} onChange={e => setSlug(e.target.value.toLowerCase().replace(/\s+/g, '-'))}
              placeholder="my-startup" className="input font-mono" />
          </Field>
          <Field label="Display name" required>
            <input value={displayName} onChange={e => setDisplayName(e.target.value)}
              placeholder="My Startup" className="input" />
          </Field>
        </div>

        <Field label="One-liner" required cls="mb-3">
          <input value={oneLiner} onChange={e => setOneLiner(e.target.value)}
            placeholder="AI-powered scheduling for small teams" className="input" />
        </Field>

        <Field label="Target URL" optional cls="mb-3">
          <input value={targetUrl} onChange={e => setTargetUrl(e.target.value)}
            placeholder="https://myproject.com" className="input font-mono" />
          <p className="text-[10px] text-[#333] mt-1">Used for UTM link generation. Can be added later.</p>
        </Field>

        <div className="mb-6">
          <p className="text-[10px] text-[#666] mb-2">Active channels <span className="text-red-400">*</span></p>
          <div className="flex gap-2">
            {CHANNELS.map(ch => (
              <button key={ch} type="button"
                onClick={() => toggleChannel(ch)}
                className={`rounded-md px-3 py-1.5 text-[11px] border transition-colors
                  ${channels.includes(ch)
                    ? 'bg-blue-950 border-blue-700 text-blue-300'
                    : 'bg-[#1a1a1a] border-[#2a2a2a] text-[#555] hover:text-[#888]'}`}>
                {ch === 'x' ? 'X (Twitter)' : ch === 'linkedin' ? 'LinkedIn' : 'Email'}
              </button>
            ))}
          </div>
        </div>

        {error && <p className="text-red-400 text-[11px] mb-4">{error}</p>}

        <div className="flex justify-end">
          <button onClick={handleNext} disabled={loading}
            className="bg-blue-500 text-white rounded-md px-5 py-2 text-[12px] font-medium hover:bg-blue-600 disabled:opacity-50">
            {loading ? 'Creating…' : 'Next →'}
          </button>
        </div>
      </div>

      <style jsx>{`
        .input {
          width: 100%;
          background: #111;
          border: 1px solid #2a2a2a;
          border-radius: 6px;
          padding: 8px 10px;
          font-size: 12px;
          color: #ccc;
          outline: none;
          box-sizing: border-box;
        }
        .input::placeholder { color: #444; }
        .input:focus { border-color: #3b82f6; }
      `}</style>
    </div>
  );
}

function Field({ label, required, optional, children, cls = 'mb-0' }: {
  label: string; required?: boolean; optional?: boolean; children: React.ReactNode; cls?: string;
}) {
  return (
    <div className={cls}>
      <div className="flex items-center gap-1.5 mb-1.5">
        <span className="text-[10px] text-[#666]">{label}</span>
        {required && <span className="text-red-400 text-[10px]">*</span>}
        {optional && <span className="text-[9px] text-[#444] bg-[#1a1a1a] border border-[#2a2a2a] rounded px-1.5 py-0.5">optional</span>}
      </div>
      {children}
    </div>
  );
}
```

- [ ] **Step 2: Create the wizard continuation (steps 2–4)**

Create `apps/dashboard/web/app/onboarding/[slug]/page.tsx`:

```tsx
'use client';
import { useEffect, useState } from 'react';
import { useParams, useRouter } from 'next/navigation';
import { api } from '@/lib/api';

const INTERVIEW_QUESTIONS = [
  { key: 'tone', q: 'What tone of voice should the content use? (e.g. casual & friendly, professional, bold)' },
  { key: 'icp_pains', q: "What are the top 2–3 pain points your ideal customer experiences?" },
  { key: 'forbidden_topics', q: 'Are there any topics or formats that should never appear in the content?' },
  { key: 'cadence', q: 'How often should content be posted? (e.g. 3× / week on Mon/Wed/Fri)' },
  { key: 'email_list', q: 'How large is the email list and what segment should receive campaigns? (or "none" if email is inactive)' },
];

function ProgressBar({ step }: { step: number }) {
  const steps = ['Basics', 'Import', 'Interview', 'Confirm'];
  return (
    <div className="flex items-center gap-2 mb-8">
      {steps.map((label, i) => (
        <div key={label} className="flex items-center gap-2">
          <div className={`w-[22px] h-[22px] rounded-full flex items-center justify-center text-[10px] font-semibold
            ${i < step ? 'bg-green-600 text-white' : i === step ? 'bg-blue-500 text-white' : 'bg-[#1a1a1a] border border-[#2a2a2a] text-[#444]'}`}>
            {i < step ? '✓' : i + 1}
          </div>
          <span className={`text-[11px] ${i === step ? 'text-white' : 'text-[#444]'}`}>{label}</span>
          {i < steps.length - 1 && <div className="h-px bg-[#1f1f1f] w-8" />}
        </div>
      ))}
    </div>
  );
}

export default function OnboardingSlugPage() {
  const { slug } = useParams<{ slug: string }>();
  const router = useRouter();
  const [step, setStep] = useState(1); // 1=import, 2=interview, 3=confirm
  const [importUrls, setImportUrls] = useState('');
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [currentQ, setCurrentQ] = useState(0);
  const [inputVal, setInputVal] = useState('');
  const [chat, setChat] = useState<{ role: 'agent' | 'user'; text: string }[]>([
    { role: 'agent', text: INTERVIEW_QUESTIONS[0].q },
  ]);
  const [memoryContent, setMemoryContent] = useState('');
  const [confirming, setConfirming] = useState(false);

  // Load memory when entering confirm step
  useEffect(() => {
    if (step === 3) {
      api.getMemory(slug).then(r => setMemoryContent(r.content)).catch(() => {});
    }
  }, [step, slug]);

  function handleSendAnswer() {
    if (!inputVal.trim()) return;
    const key = INTERVIEW_QUESTIONS[currentQ].key;
    const newAnswers = { ...answers, [key]: inputVal.trim() };
    setAnswers(newAnswers);
    setChat(prev => [...prev, { role: 'user', text: inputVal.trim() }]);
    setInputVal('');

    const nextQ = currentQ + 1;
    if (nextQ < INTERVIEW_QUESTIONS.length) {
      setCurrentQ(nextQ);
      setTimeout(() => {
        setChat(prev => [...prev, { role: 'agent', text: INTERVIEW_QUESTIONS[nextQ].q }]);
      }, 400);
    } else {
      setTimeout(() => {
        setChat(prev => [...prev, { role: 'agent', text: "All done! Click 'Next' to review and confirm." }]);
      }, 400);
    }
  }

  async function handleConfirm() {
    setConfirming(true);
    try {
      await api.confirmOnboarding(slug, memoryContent, answers);
      router.push(`/projects/${slug}/queue`);
    } finally {
      setConfirming(false);
    }
  }

  return (
    <div className="min-h-screen bg-[#0a0a0a] text-white flex items-start justify-center pt-16 px-4">
      <div className="w-full max-w-xl">
        <ProgressBar step={step} />

        {/* Step 2: Import */}
        {step === 1 && (
          <>
            <h2 className="text-[16px] font-semibold mb-1">Import context</h2>
            <p className="text-[12px] text-[#555] mb-6">URLs and files to bootstrap the marketer memory — optional</p>
            <div className="mb-3">
              <p className="text-[10px] text-[#666] mb-1.5">URLs (one per line)</p>
              <textarea value={importUrls} onChange={e => setImportUrls(e.target.value)}
                rows={3} placeholder={"https://myproject.com\nhttps://twitter.com/myproject"}
                className="w-full bg-[#111] border border-[#2a2a2a] rounded-md p-2.5 text-[11px] text-[#ccc] font-mono outline-none resize-none focus:border-blue-500/50" />
            </div>
            <div className="bg-[#0d0d0d] border border-dashed border-[#2a2a2a] rounded-lg p-6 text-center mb-6">
              <p className="text-[12px] text-[#555]">Drop .md, .pdf, .txt files here</p>
              <p className="text-[10px] text-[#333] mt-1">or click to browse</p>
            </div>
            <div className="flex justify-between">
              <button onClick={() => router.push('/onboarding/new')} className="btn-ghost">← Back</button>
              <div className="flex gap-2">
                <button onClick={() => setStep(2)} className="btn-ghost">Skip</button>
                <button onClick={() => setStep(2)} className="btn-primary">Import & Next →</button>
              </div>
            </div>
          </>
        )}

        {/* Step 3: Interview */}
        {step === 2 && (
          <>
            <h2 className="text-[16px] font-semibold mb-1">Quick interview</h2>
            <p className="text-[12px] text-[#555] mb-4">Answer a few questions to fill in the marketer memory.</p>
            <div className="flex flex-col gap-3 mb-4 max-h-72 overflow-y-auto">
              {chat.map((msg, i) => (
                <div key={i} className={`flex gap-2.5 ${msg.role === 'user' ? 'justify-end' : ''}`}>
                  {msg.role === 'agent' && (
                    <div className="w-6 h-6 bg-[#1a1a1a] border border-[#2a2a2a] rounded-full flex items-center justify-center flex-shrink-0 mt-0.5">
                      <svg width="10" height="10" viewBox="0 0 10 10" fill="none">
                        <circle cx="5" cy="5" r="4" stroke="#555" strokeWidth="0.8"/>
                        <path d="M3.5 4C3.5 3.17 4.17 2.5 5 2.5S6.5 3.17 6.5 4c0 .8-.8 1.2-1.5 1.2M5 7v.5" stroke="#555" strokeWidth="0.8" strokeLinecap="round"/>
                      </svg>
                    </div>
                  )}
                  <div className={`max-w-[80%] rounded-lg px-3 py-2 text-[12px] leading-relaxed
                    ${msg.role === 'agent'
                      ? 'bg-[#111] border border-[#1f1f1f] text-[#ccc] rounded-tl-sm'
                      : 'bg-blue-950 border border-blue-800 text-blue-200 rounded-tr-sm'}`}>
                    {msg.text}
                  </div>
                </div>
              ))}
            </div>
            {currentQ < INTERVIEW_QUESTIONS.length && (
              <div className="flex gap-2 mb-2">
                <input autoFocus value={inputVal} onChange={e => setInputVal(e.target.value)}
                  onKeyDown={e => e.key === 'Enter' && handleSendAnswer()}
                  placeholder="Type your answer…"
                  className="flex-1 bg-[#111] border border-[#2a2a2a] rounded-md px-3 py-2 text-[12px] text-[#ccc] outline-none focus:border-blue-500/50" />
                <button onClick={handleSendAnswer} className="btn-primary px-4">Send</button>
              </div>
            )}
            <p className="text-[10px] text-[#444] mb-4">
              Question {Math.min(currentQ + 1, INTERVIEW_QUESTIONS.length)} of {INTERVIEW_QUESTIONS.length}
            </p>
            <div className="flex justify-between">
              <button onClick={() => setStep(1)} className="btn-ghost">← Back</button>
              <button onClick={() => setStep(3)} className="btn-primary">Next →</button>
            </div>
          </>
        )}

        {/* Step 4: Confirm */}
        {step === 3 && (
          <>
            <h2 className="text-[16px] font-semibold mb-1">Review memory</h2>
            <p className="text-[12px] text-[#555] mb-4">Edit anything before activating the project.</p>
            <div className="bg-[#0d0d0d] border border-[#1a1a1a] rounded-lg overflow-hidden mb-4">
              <div className="px-3 py-1.5 border-b border-[#1a1a1a]">
                <span className="text-[9px] text-[#444] font-mono">marketer.md</span>
              </div>
              <textarea value={memoryContent} onChange={e => setMemoryContent(e.target.value)} rows={10}
                className="w-full bg-transparent border-none outline-none p-4 text-[11px] text-[#ccc] leading-[1.7] resize-none font-mono" />
            </div>
            <div className="flex justify-between">
              <button onClick={() => setStep(2)} className="btn-ghost">← Back</button>
              <button onClick={handleConfirm} disabled={confirming}
                className="bg-green-500 text-black rounded-md px-5 py-2 text-[12px] font-semibold hover:bg-green-400 disabled:opacity-50">
                {confirming ? 'Activating…' : 'Confirm & Activate'}
              </button>
            </div>
          </>
        )}
      </div>

      <style jsx>{`
        .btn-primary {
          background: #3b82f6; color: white; border: none;
          border-radius: 6px; padding: 7px 16px; font-size: 12px;
          font-weight: 500; cursor: pointer;
        }
        .btn-primary:hover { background: #2563eb; }
        .btn-primary:disabled { opacity: 0.5; }
        .btn-ghost {
          background: #1a1a1a; border: 1px solid #2a2a2a; color: #888;
          border-radius: 6px; padding: 7px 14px; font-size: 12px; cursor: pointer;
        }
        .btn-ghost:hover { border-color: #444; }
      `}</style>
    </div>
  );
}
```

- [ ] **Step 3: Verify wizard end-to-end in browser**

1. Go to `http://localhost:3000/projects`, click "New project"
2. Fill in step 1, click "Next →" — should redirect to `/onboarding/[slug]`
3. Step 2: click "Skip"
4. Step 3: answer all 5 questions, click "Next →"
5. Step 4: review marketer.md, click "Confirm & Activate"
6. Should redirect to `/projects/[slug]/queue`
7. Back in `/projects`, the new project should appear with status `active`

- [ ] **Step 4: Commit**

```bash
git add apps/dashboard/web/app/onboarding/
git commit -m "feat: onboarding wizard UI (4-step)"
```

---

### Task 12: Wire up main.py + full integration check

**Files:**
- Modify: `apps/dashboard/api/main.py` (ensure all routers uncommented)

- [ ] **Step 1: Verify main.py has all routers registered**

`apps/dashboard/api/main.py` should already be correct from Task 4. Verify it imports and registers: `projects_router`, `drafts_router`, `memory_router`, `analytics_router`, `runs_router`, `onboarding_router`, `shortener_router`.

- [ ] **Step 2: Run the full test suite**

```bash
uv run pytest tests/ -v
```

Expected: All existing + new tests pass. If any integration test fails due to import errors (missing router files), check that all Task steps were completed in order.

- [ ] **Step 3: Run lint**

```bash
uv run ruff check . && uv run ruff format .
```

Fix any issues, then:

```bash
git add -u
git commit -m "fix: lint"
```

- [ ] **Step 4: Smoke-test the full app**

With both servers running:

```bash
# Terminal 1
docker compose up -d postgres
uv run alembic upgrade head
uv run uvicorn apps.dashboard.api.main:app --reload --port 8000

# Terminal 2
cd apps/dashboard/web && npm run dev
```

Walk through:
1. Login → redirected to `/projects`
2. kbtu-bot card shows pending count and last run
3. Click "Open →" → queue page dark, drafts expand on click
4. `/projects/kbtu-bot/memory` → marketer.md loads, edit + save (Ctrl+S) works
5. `/projects/kbtu-bot/analytics` → stats visible
6. `/projects/kbtu-bot/runs` → run history visible
7. New project wizard: create project → activate → visible in projects list

- [ ] **Step 5: Final commit**

```bash
git add .
git commit -m "feat: complete dashboard UI v1"
```
