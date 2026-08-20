"""Buffered-due-date logic shared by the brief, upcoming and calendar views."""

from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Assignment, Course, UserSettings
from app.schemas import AssignmentOut

SUBMITTED_STATUSES = {"submitted", "graded", "excused"}


def local_zone(tz_name: str) -> ZoneInfo:
    try:
        return ZoneInfo(tz_name)
    except Exception:
        return ZoneInfo("UTC")


def today_in(tz_name: str) -> date:
    return datetime.now(local_zone(tz_name)).date()


def end_of_day_utc(day: date, tz_name: str) -> datetime:
    """Naive-UTC instant at which `day` ends in the configured local timezone."""
    local_end = datetime.combine(day + timedelta(days=1), datetime.min.time(), local_zone(tz_name))
    return local_end.astimezone(timezone.utc).replace(tzinfo=None)


def effective_buffer_days(course: Course, settings: UserSettings) -> int:
    if course.buffer_days_override is not None:
        return course.buffer_days_override
    return settings.buffer_days


def buffered_due_at(assignment: Assignment, buffer_days: int) -> datetime | None:
    if assignment.due_at is None:
        return None
    return assignment.due_at - timedelta(days=buffer_days)


def is_outstanding(assignment: Assignment) -> bool:
    if assignment.kind != "assignment":
        return False
    if assignment.manually_completed:
        return False
    return assignment.submission_status not in SUBMITTED_STATUSES


def to_out(assignment: Assignment, course: Course, buffer_days: int) -> AssignmentOut:
    return AssignmentOut(
        id=assignment.id,
        canvas_assignment_id=assignment.canvas_assignment_id,
        source=assignment.source,
        kind=assignment.kind,
        manually_completed=assignment.manually_completed,
        course_id=course.id,
        course_name=course.name,
        name=assignment.name,
        description=assignment.description,
        due_at=assignment.due_at,
        buffered_due_at=buffered_due_at(assignment, buffer_days),
        buffer_days=buffer_days,
        points_possible=assignment.points_possible,
        html_url=assignment.html_url,
        submission_status=assignment.submission_status,
    )


def _load(session: Session) -> tuple[UserSettings, list[tuple[Assignment, Course]]]:
    settings = get_or_create_settings(session)
    rows = session.execute(
        select(Assignment, Course).join(Course, Assignment.course_id == Course.id)
    ).all()
    return settings, [(a, c) for a, c in rows]


def get_or_create_settings(session: Session) -> UserSettings:
    settings = session.get(UserSettings, 1)
    if settings is None:
        settings = UserSettings(id=1)
        session.add(settings)
        session.commit()
    return settings


def todays_brief(session: Session, tz_name: str, today: date | None = None) -> list[AssignmentOut]:
    """Outstanding assignments whose buffered due date has arrived (or passed)."""
    day = today or today_in(tz_name)
    cutoff = end_of_day_utc(day, tz_name)
    user_settings, rows = _load(session)

    items: list[AssignmentOut] = []
    for assignment, course in rows:
        if not is_outstanding(assignment):
            continue
        buffer_days = effective_buffer_days(course, user_settings)
        buffered = buffered_due_at(assignment, buffer_days)
        if buffered is None or buffered > cutoff:
            continue
        items.append(to_out(assignment, course, buffer_days))

    items.sort(key=lambda i: (i.due_at is None, i.due_at or datetime.max))
    return items


def upcoming(
    session: Session, tz_name: str, days: int = 7, today: date | None = None
) -> list[AssignmentOut]:
    """Outstanding assignments whose buffered due date falls in the next `days` days."""
    day = today or today_in(tz_name)
    start = end_of_day_utc(day, tz_name)
    end = end_of_day_utc(day + timedelta(days=days), tz_name)
    user_settings, rows = _load(session)

    items: list[AssignmentOut] = []
    for assignment, course in rows:
        if not is_outstanding(assignment):
            continue
        buffer_days = effective_buffer_days(course, user_settings)
        buffered = buffered_due_at(assignment, buffer_days)
        if buffered is None or not (start < buffered <= end):
            continue
        items.append(to_out(assignment, course, buffer_days))

    items.sort(key=lambda i: (i.due_at is None, i.due_at or datetime.max))
    return items


def calendar_range(session: Session, start: date, end: date, tz_name: str) -> list[AssignmentOut]:
    """Every assignment with a buffered due date inside [start, end], submitted or not."""
    lower = end_of_day_utc(start - timedelta(days=1), tz_name)
    upper = end_of_day_utc(end, tz_name)
    user_settings, rows = _load(session)

    items: list[AssignmentOut] = []
    for assignment, course in rows:
        buffer_days = effective_buffer_days(course, user_settings)
        buffered = buffered_due_at(assignment, buffer_days)
        if buffered is None or not (lower < buffered <= upper):
            continue
        items.append(to_out(assignment, course, buffer_days))

    items.sort(key=lambda i: i.buffered_due_at or datetime.max)
    return items
