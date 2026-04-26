# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this project is

Solo-Business is a multi-agent content marketing platform. A LangGraph "marketer" graph runs on a cron schedule, researches topics, drafts X (Twitter) posts, and enqueues them for human review. A CEO approves or rejects drafts through a Next.js dashboard backed by a FastAPI API. Approved drafts are auto-published to X via a background task.

## Commands

All Python commands use `uv run`. All frontend commands run from `apps/dashboard/web/`.

```bash
# Start Postgres
docker compose up -d postgres

# Install deps
uv sync

# Run DB migrations
uv run alembic upgrade head

# Bootstrap the kbtu-bot project (seed DB + memory files)
uv run python -m scripts.bootstrap_kbtu_project

# Run the full e2e smoke test
uv run python -m scripts.e2e_smoke

# Dashboard API (port 8000)
uv run uvicorn apps.dashboard.api.main:app --reload --port 8000

# Dashboard frontend (port 3000)
cd apps/dashboard/web && npm run dev

# Worker in cron mode
uv run python -m apps.worker.main

# Single cron tick
uv run python -m apps.worker.main --once

# Tests
uv run pytest                        # all
uv run pytest tests/unit -v          # unit only
uv run pytest tests/integration      # integration (needs live Postgres)
uv run pytest tests/unit/test_draft_x_node.py -v  # single file

# Lint
uv run ruff check .
uv run ruff format .
```

## Architecture

### Data flow (one cron tick)

```
APScheduler cron → marketer LangGraph graph
  load_context → research → strategize → draft_x → enqueue
                                                        ↓
                                               drafts table (status=pending)
                                                        ↓
                                         CEO reviews in Next.js dashboard
                                                        ↓
                              approve → publish_approved_draft (background task)
                              reject  → memory log updated
```

### Key modules

- **`apps/worker/graphs/marketer.py`** — builds and invokes the LangGraph `StateGraph`. State type is `MarketerState` in `apps/worker/state.py`.
- **`apps/worker/graphs/publish.py`** — background task that publishes an approved draft to X via `XPublisher`, then calls `mark_published`.
- **`apps/worker/nodes/`** — one file per graph node (`load_context`, `research`, `strategize`, `draft_x`, `enqueue`).
- **`apps/worker/mcp_client.py`** — single import surface for all MCP server entry points. In Plan 1 these are in-process Python calls; a future plan will swap to remote FastMCP transports.
- **`mcp_servers/`** — five FastMCP servers, each self-contained:
  - `memory_markdown` — reads/writes per-project markdown files under `data/projects/<slug>/`
  - `queue_postgres` — CRUD on the `drafts` table (enqueue, list_pending, approve, reject, mark_published)
  - `search_tavily` — wraps Tavily API for research
  - `shortener_utm` — creates short codes in `utm_links`, logs clicks in `clicks`
  - `publisher_x` — posts to X via Tweepy
- **`apps/dashboard/api/`** — FastAPI app with two routers: `drafts` (list/approve/reject) and `shortener` (`/r/<code>` redirect + click logging). All endpoints under `/api/projects/{slug}/` require a Bearer token matching `DASHBOARD_AUTH_TOKEN`.
- **`apps/dashboard/web/`** — Next.js 15 app (App Router) with shadcn/ui. Pages: login, root redirect, `/projects/[slug]/queue`. API calls go through `lib/api.ts`.
- **`shared/db/models.py`** — SQLAlchemy ORM: `Project`, `AgentRun`, `Draft`, `UtmLink`, `Click`, `CeoInput`, `ResearchSeen`.
- **`shared/config.py`** — `Settings` (pydantic-settings, `.env`). Access via `get_settings()` (cached with `lru_cache`). The `database_url` validator normalizes `postgres://` → `postgresql+asyncpg://`.
- **`alembic/versions/`** — migration history. Run `alembic upgrade head` to apply.

### Project memory

Each project has a markdown memory directory at `data/projects/<slug>/`. `MemoryStore` reads and appends sections to these files. The worker reads memory in `load_context_node` and writes rejection rationale back in the reject endpoint.

## Configuration (`.env`)

Required: `DATABASE_URL`, `DASHBOARD_AUTH_TOKEN`  
Optional for full run: `ANTHROPIC_API_KEY`, `TAVILY_API_KEY`, `X_API_KEY`, `X_API_SECRET`, `X_ACCESS_TOKEN`, `X_ACCESS_TOKEN_SECRET`  
Tunable: `ACTIVE_PROJECT_SLUG` (default `kbtu-bot`), `MARKETER_CRON` (default `0 10 * * 1,3,5`), `SHORTENER_BASE_URL`, `DATA_DIR`

## Testing conventions

- Integration tests hit a real Postgres DB (configured via `DATABASE_URL` in `.env`). The session-scoped `engine` fixture in `tests/conftest.py` creates all tables; each test session rolls back.
- Unit tests mock MCP clients and DB sessions with `pytest-mock`.
- `asyncio_mode = "auto"` — all async tests work without explicit `@pytest.mark.asyncio`.
