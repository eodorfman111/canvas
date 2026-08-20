"""Canvas calendar-feed (.ics) sync.

Schools that disable personal access tokens still expose the per-user calendar feed
(Canvas → Calendar → "Calendar Feed"), a secret URL that needs no authentication. It carries
assignment titles, due dates and Canvas links, but no submission state — those items are
completed by hand in the UI.
"""

import logging
import re
from dataclasses import dataclass
from datetime import datetime, timezone

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.brief import get_or_create_settings
from app.models import Assignment, Course
from app.schemas import SyncResult

logger = logging.getLogger(__name__)

_ASSIGNMENT_UID = re.compile(r"assignment[-_](\d+)")
# Canvas writes summaries as "Essay Draft [AML2020]" or "Quiz 5 [Data Structures]".
_SUMMARY_COURSE = re.compile(r"^(?P<name>.*?)\s*\[(?P<course>[^\]]+)\]\s*$")
# Class meetings come through titled by section, e.g. "COP4600-0647,1089 - Operating Systems".
_COURSE_CODE_PREFIX = re.compile(r"^(?P<course>[A-Z]{2,4}\s?\d{4}[A-Z]?)\b")


@dataclass
class IcsEvent:
    uid: str
    summary: str
    due_at: datetime | None
    url: str | None
    description: str | None

    @property
    def kind(self) -> str:
        """Canvas UIDs distinguish assignments (`event-assignment-<id>`) from calendar
        entries such as class meetings (`event-calendar-event-<id>`)."""
        return "assignment" if _ASSIGNMENT_UID.search(self.uid) else "event"


def unfold(text: str) -> list[str]:
    """RFC 5545 line unfolding: continuation lines start with a space or tab."""
    lines: list[str] = []
    for raw in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if raw[:1] in (" ", "\t") and lines:
            lines[-1] += raw[1:]
        else:
            lines.append(raw)
    return lines


def unescape(value: str) -> str:
    return (
        value.replace("\\n", "\n")
        .replace("\\N", "\n")
        .replace("\\,", ",")
        .replace("\\;", ";")
        .replace("\\\\", "\\")
    )


def parse_ics_datetime(value: str) -> datetime | None:
    """Parse DTSTART/DUE values into naive UTC. Date-only values land at end of day."""
    value = value.strip()
    for fmt, is_utc in (("%Y%m%dT%H%M%SZ", True), ("%Y%m%dT%H%M%S", False)):
        try:
            parsed = datetime.strptime(value, fmt)
        except ValueError:
            continue
        return parsed.replace(tzinfo=None) if is_utc else parsed
    try:
        day = datetime.strptime(value, "%Y%m%d")
    except ValueError:
        return None
    return day.replace(hour=23, minute=59)


def parse_ics(text: str) -> list[IcsEvent]:
    events: list[IcsEvent] = []
    current: dict[str, str] | None = None

    for line in unfold(text):
        if line.startswith("BEGIN:VEVENT"):
            current = {}
            continue
        if line.startswith("END:VEVENT"):
            if current is not None:
                due = current.get("DTSTART") or current.get("DUE") or current.get("DTEND")
                events.append(
                    IcsEvent(
                        uid=current.get("UID", ""),
                        summary=unescape(current.get("SUMMARY", "")).strip(),
                        due_at=parse_ics_datetime(due) if due else None,
                        url=current.get("URL") or None,
                        description=unescape(current["DESCRIPTION"])
                        if "DESCRIPTION" in current
                        else None,
                    )
                )
            current = None
            continue
        if current is None or ":" not in line:
            continue
        prop, value = line.split(":", 1)
        current[prop.split(";", 1)[0].upper()] = value

    return [event for event in events if event.uid]


def split_summary(summary: str) -> tuple[str, str | None]:
    match = _SUMMARY_COURSE.match(summary)
    if match:
        return match.group("name").strip(), match.group("course").strip()
    prefix = _COURSE_CODE_PREFIX.match(summary)
    if prefix:
        return summary, prefix.group("course").replace(" ", "")
    return summary, None


def _course_for(session: Session, label: str | None) -> Course:
    name = label or "Unfiled"
    course = session.scalar(select(Course).where(Course.name == name))
    if course is None:
        course = session.scalar(select(Course).where(Course.course_code == name))
    if course is None:
        course = Course(canvas_course_id=None, name=name, course_code=label)
        session.add(course)
        session.flush()
    return course


async def fetch_ics(url: str) -> str:
    async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
        response = await client.get(url)
        response.raise_for_status()
        return response.text


def upsert_events(session: Session, events: list[IcsEvent]) -> int:
    count = 0
    for event in events:
        name, course_label = split_summary(event.summary)
        if not name:
            continue
        course = _course_for(session, course_label)
        assignment = session.scalar(select(Assignment).where(Assignment.external_uid == event.uid))
        if assignment is None:
            assignment = Assignment(external_uid=event.uid, course_id=course.id, name=name)
            session.add(assignment)
        canvas_id = _ASSIGNMENT_UID.search(event.uid)
        assignment.canvas_assignment_id = int(canvas_id.group(1)) if canvas_id else None
        assignment.source = "ics"
        assignment.kind = event.kind
        assignment.course_id = course.id
        assignment.name = name
        assignment.description = event.description
        assignment.due_at = event.due_at
        assignment.html_url = event.url
        assignment.updated_at = datetime.utcnow()
        session.flush()
        count += 1
    return count


async def sync_from_feed(session: Session, url: str) -> SyncResult:
    events = parse_ics(await fetch_ics(url))
    assignments = upsert_events(session, events)
    synced_at = datetime.now(timezone.utc).replace(tzinfo=None)
    user_settings = get_or_create_settings(session)
    user_settings.last_synced_at = synced_at
    session.commit()
    logger.info("Calendar feed sync complete: %s events", assignments)
    return SyncResult(
        courses=len({a.course_id for a in session.scalars(select(Assignment))}),
        assignments=assignments,
        synced_at=synced_at,
    )
