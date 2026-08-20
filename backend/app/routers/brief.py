from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app import brief as brief_logic
from app.config import Settings, get_settings
from app.db import get_session
from app.schemas import AssignmentOut, BriefOut

router = APIRouter(tags=["brief"])


@router.get("/brief/today", response_model=BriefOut)
def get_today(
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> BriefOut:
    today = brief_logic.today_in(settings.timezone)
    items = brief_logic.todays_brief(session, settings.timezone, today)
    user_settings = brief_logic.get_or_create_settings(session)
    return BriefOut(generated_for=today, buffer_days=user_settings.buffer_days, items=items)


@router.get("/brief/upcoming", response_model=list[AssignmentOut])
def get_upcoming(
    days: int = Query(default=7, ge=1, le=90),
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> list[AssignmentOut]:
    return brief_logic.upcoming(session, settings.timezone, days)


@router.get("/calendar", response_model=list[AssignmentOut])
def get_calendar(
    start: date,
    end: date,
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> list[AssignmentOut]:
    return brief_logic.calendar_range(session, start, end, settings.timezone)
