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
