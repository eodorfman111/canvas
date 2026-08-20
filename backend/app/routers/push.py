from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db import get_session
from app.models import PushSubscription
from app.push import build_brief_message, send_to_all
from app.schemas import PushConfigOut, PushSubscriptionIn

router = APIRouter(prefix="/push", tags=["push"])


@router.get("/config", response_model=PushConfigOut)
def push_config(settings: Settings = Depends(get_settings)) -> PushConfigOut:
    return PushConfigOut(
        public_key=settings.vapid_public_key,
        configured=bool(settings.vapid_public_key and settings.vapid_private_key),
    )


@router.post("/subscribe", status_code=201)
def subscribe(
    payload: PushSubscriptionIn, session: Session = Depends(get_session)
) -> dict[str, str]:
    existing = session.scalar(
        select(PushSubscription).where(PushSubscription.endpoint == payload.endpoint)
    )
    if existing is None:
        session.add(
            PushSubscription(
                endpoint=payload.endpoint,
                p256dh=payload.keys.p256dh,
                auth=payload.keys.auth,
            )
        )
    else:
        existing.p256dh = payload.keys.p256dh
        existing.auth = payload.keys.auth
    session.commit()
    return {"status": "subscribed"}


@router.post("/unsubscribe")
def unsubscribe(payload: dict[str, str], session: Session = Depends(get_session)) -> dict[str, str]:
    endpoint = payload.get("endpoint")
    if not endpoint:
        raise HTTPException(status_code=400, detail="endpoint is required")
    subscription = session.scalar(
        select(PushSubscription).where(PushSubscription.endpoint == endpoint)
    )
    if subscription is not None:
        session.delete(subscription)
        session.commit()
    return {"status": "unsubscribed"}


@router.post("/test")
def send_test(
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> dict[str, int | str]:
    message = build_brief_message(session, settings.timezone) or (
        "Canvas Daily Brief",
        "Nothing due within your buffer right now.",
    )
    sent = send_to_all(session, settings, *message)
    return {"sent": sent, "title": message[0]}
