import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from apps.dashboard.api.auth import require_bearer
from apps.shared.config import get_settings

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
    updated_iso = datetime.datetime.fromtimestamp(updated_at, tz=datetime.timezone.utc).isoformat()
    return {"content": content, "updated_at": updated_iso}


@router.put("/{slug}/memory")
async def save_memory(slug: str, body: SaveMemoryBody) -> dict:
    path = _marketer_path(slug)
    if not path.parent.exists():
        raise HTTPException(404, f"project directory not found for {slug!r}")
    path.write_text(body.content, encoding="utf-8")
    return {"ok": True}
