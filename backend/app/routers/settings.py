from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.brief import get_or_create_settings
from app.db import get_session
from app.models import UserSettings
from app.schemas import SettingsOut, SettingsUpdate

router = APIRouter(prefix="/settings", tags=["settings"])


@router.get("", response_model=SettingsOut)
def read_settings(session: Session = Depends(get_session)) -> UserSettings:
    return get_or_create_settings(session)


@router.patch("", response_model=SettingsOut)
def update_settings(
    payload: SettingsUpdate, session: Session = Depends(get_session)
) -> UserSettings:
    settings = get_or_create_settings(session)
    for field, value in payload.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(settings, field, value)
    session.commit()
    return settings
