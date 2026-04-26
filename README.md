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
