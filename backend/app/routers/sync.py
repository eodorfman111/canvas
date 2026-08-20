from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.canvas import CanvasError
from app.config import Settings, get_settings
from app.db import get_session
from app.schemas import SyncResult
from app.sync import sync_all

router = APIRouter(tags=["sync"])


@router.post("/sync", response_model=SyncResult)
async def trigger_sync(
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> SyncResult:
    try:
        return await sync_all(session, settings)
    except CanvasError as exc:
        session.rollback()
        raise HTTPException(status_code=502, detail=str(exc)) from exc
