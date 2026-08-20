import httpx
from fastapi import APIRouter, Depends, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.canvas import CanvasError
from app.config import Settings, get_settings
from app.db import get_session
from app.importer import ImportError_, import_csv
from app.schemas import ImportResult, SyncResult
from app.sync import sync_active_source

router = APIRouter(tags=["sync"])


@router.post("/sync", response_model=SyncResult)
async def trigger_sync(
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> SyncResult:
    try:
        return await sync_active_source(session, settings)
    except CanvasError as exc:
        session.rollback()
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except httpx.HTTPError as exc:
        session.rollback()
        raise HTTPException(status_code=502, detail=f"Calendar feed fetch failed: {exc}") from exc


@router.post("/import/csv", response_model=ImportResult)
async def upload_csv(
    file: UploadFile,
    session: Session = Depends(get_session),
) -> ImportResult:
    content = (await file.read()).decode("utf-8-sig", errors="replace")
    try:
        return ImportResult(imported=import_csv(session, content))
    except ImportError_ as exc:
        session.rollback()
        raise HTTPException(status_code=400, detail=str(exc)) from exc
