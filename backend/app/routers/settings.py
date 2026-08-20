from urllib.parse import urlparse

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.brief import get_or_create_settings
from app.config import Settings, get_settings
from app.db import get_session
from app.models import UserSettings
from app.schemas import SettingsOut, SettingsUpdate
from app.sync import active_source

router = APIRouter(prefix="/settings", tags=["settings"])


def to_out(user_settings: UserSettings, session: Session, settings: Settings) -> SettingsOut:
    host = urlparse(user_settings.ics_feed_url).hostname if user_settings.ics_feed_url else None
    return SettingsOut(
        buffer_days=user_settings.buffer_days,
        notification_time=user_settings.notification_time,
        notifications_enabled=user_settings.notifications_enabled,
        last_synced_at=user_settings.last_synced_at,
        ics_feed_configured=bool(user_settings.ics_feed_url),
        ics_feed_host=host,
        sync_source=active_source(session, settings),
    )


@router.get("", response_model=SettingsOut)
def read_settings(
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> SettingsOut:
    return to_out(get_or_create_settings(session), session, settings)


@router.patch("", response_model=SettingsOut)
def update_settings(
    payload: SettingsUpdate,
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> SettingsOut:
    user_settings = get_or_create_settings(session)
    changes = payload.model_dump(exclude_unset=True)

    if "ics_feed_url" in changes:
        raw = (changes.pop("ics_feed_url") or "").strip()
        if raw and not raw.startswith(("http://", "https://", "webcal://")):
            raise HTTPException(status_code=400, detail="Feed URL must be an http(s) or webcal URL")
        user_settings.ics_feed_url = raw.replace("webcal://", "https://", 1) if raw else None

    for field, value in changes.items():
        if value is not None:
            setattr(user_settings, field, value)

    session.commit()
    return to_out(user_settings, session, settings)
