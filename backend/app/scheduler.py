"""Background jobs: periodic Canvas sync and the daily brief notification.

The notification time lives in the database and is user-editable, so a minute-resolution
tick checks it rather than registering a fixed cron trigger.
"""

import logging
from datetime import date, datetime

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from app.brief import get_or_create_settings, local_zone
from app.config import Settings
from app.db import SessionLocal
from app.push import send_daily_brief
from app.sync import run_scheduled_sync

logger = logging.getLogger(__name__)

_last_notified_on: date | None = None


def _notification_tick(settings: Settings) -> None:
    global _last_notified_on
    now = datetime.now(local_zone(settings.timezone))
    session = SessionLocal()
    try:
        user_settings = get_or_create_settings(session)
        target = user_settings.notification_time
        enabled = user_settings.notifications_enabled
    finally:
        session.close()

    if not enabled or now.strftime("%H:%M") != target or _last_notified_on == now.date():
        return
    _last_notified_on = now.date()
    send_daily_brief(settings)


def create_scheduler(settings: Settings) -> AsyncIOScheduler:
    scheduler = AsyncIOScheduler(timezone="UTC")
    scheduler.add_job(
        run_scheduled_sync,
        "interval",
        minutes=settings.sync_interval_minutes,
        args=[settings],
        id="canvas_sync",
        max_instances=1,
        coalesce=True,
    )
    scheduler.add_job(
        _notification_tick,
        "cron",
        minute="*",
        args=[settings],
        id="daily_brief_notification",
        max_instances=1,
        coalesce=True,
    )
    return scheduler
