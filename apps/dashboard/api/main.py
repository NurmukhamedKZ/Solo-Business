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
