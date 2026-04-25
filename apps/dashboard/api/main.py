from fastapi import FastAPI

from apps.dashboard.api.drafts import router as drafts_router
from apps.dashboard.api.shortener import router as shortener_router

app = FastAPI(title="Solo-Business Dashboard API")


@app.get("/health")
async def health() -> dict:
    return {"ok": True}


app.include_router(drafts_router)
app.include_router(shortener_router)
