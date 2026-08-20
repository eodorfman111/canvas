"""Web push delivery for the daily brief notification."""

import json
import logging

from pywebpush import WebPushException, webpush
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.brief import get_or_create_settings, todays_brief
from app.config import Settings
from app.db import SessionLocal
from app.models import PushSubscription

logger = logging.getLogger(__name__)


def build_brief_message(session: Session, tz_name: str) -> tuple[str, str] | None:
    items = todays_brief(session, tz_name)
    if not items:
        return None
    title = f"{len(items)} thing{'s' if len(items) != 1 else ''} to work on today"
    preview = "; ".join(f"{i.name} ({i.course_name})" for i in items[:3])
    if len(items) > 3:
        preview += f" +{len(items) - 3} more"
    return title, preview


def send_to_all(session: Session, settings: Settings, title: str, body: str) -> int:
    if not settings.vapid_private_key:
        logger.warning("VAPID keys not configured; skipping push")
        return 0

    payload = json.dumps({"title": title, "body": body, "url": "/"})
    sent = 0
    for subscription in session.scalars(select(PushSubscription)):
        try:
            webpush(
                subscription_info={
                    "endpoint": subscription.endpoint,
                    "keys": {"p256dh": subscription.p256dh, "auth": subscription.auth},
                },
                data=payload,
                vapid_private_key=settings.vapid_private_key,
                vapid_claims={"sub": settings.vapid_subject},
            )
            sent += 1
        except WebPushException as exc:
            status = getattr(exc.response, "status_code", None)
            if status in (404, 410):
                session.delete(subscription)
            else:
                logger.warning("Web push failed: %s", exc)
    session.commit()
    return sent


def send_daily_brief(settings: Settings) -> int:
    session = SessionLocal()
    try:
        user_settings = get_or_create_settings(session)
        if not user_settings.notifications_enabled:
            return 0
        message = build_brief_message(session, settings.timezone)
        if message is None:
            return 0
        return send_to_all(session, settings, *message)
    except Exception:
        logger.exception("Daily brief push failed")
        return 0
    finally:
        session.close()
