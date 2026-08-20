"""Manual CSV import — the fallback when neither an API token nor a calendar feed is available.

Expected header (case-insensitive, extra columns ignored):
    course,name,due_at,points_possible,url
`due_at` accepts ISO-8601 (``2026-03-12T23:59``) or ``YYYY-MM-DD``.
"""

import csv
import hashlib
import io
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Assignment, Course

REQUIRED_COLUMNS = {"course", "name", "due_at"}


class ImportError_(ValueError):
    """Raised when the uploaded CSV cannot be interpreted."""


def parse_due(value: str) -> datetime | None:
    value = (value or "").strip()
    if not value:
        return None
    for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            parsed = datetime.strptime(value, fmt)
        except ValueError:
            continue
        if fmt == "%Y-%m-%d":
            parsed = parsed.replace(hour=23, minute=59)
        return parsed
    raise ImportError_(f"Unrecognized due date: {value!r}")


def _uid(course: str, name: str, due: datetime | None) -> str:
    digest = hashlib.sha1(
        f"{course.lower()}|{name.lower()}|{due.isoformat() if due else ''}".encode()
    ).hexdigest()[:16]
    return f"manual-{digest}"


def _course_for(session: Session, name: str) -> Course:
    course = session.scalar(select(Course).where(Course.name == name))
    if course is None:
        course = session.scalar(select(Course).where(Course.course_code == name))
    if course is None:
        course = Course(canvas_course_id=None, name=name)
        session.add(course)
        session.flush()
    return course


def import_csv(session: Session, content: str) -> int:
    reader = csv.DictReader(io.StringIO(content))
    if reader.fieldnames is None:
        raise ImportError_("CSV is empty")

    normalized = {(field or "").strip().lower(): field for field in reader.fieldnames}
    missing = REQUIRED_COLUMNS - normalized.keys()
    if missing:
        raise ImportError_(f"Missing required column(s): {', '.join(sorted(missing))}")

    def cell(row: dict[str, str | None], key: str) -> str:
        source = normalized.get(key)
        return (row.get(source) or "").strip() if source else ""

    imported = 0
    for row in reader:
        course_name = cell(row, "course")
        name = cell(row, "name")
        if not course_name or not name:
            continue

        due_at = parse_due(cell(row, "due_at"))
        course = _course_for(session, course_name)
        uid = _uid(course_name, name, due_at)
        assignment = session.scalar(select(Assignment).where(Assignment.external_uid == uid))
        if assignment is None:
            assignment = Assignment(external_uid=uid, course_id=course.id, name=name)
            session.add(assignment)

        points = cell(row, "points_possible")
        assignment.source = "manual"
        assignment.course_id = course.id
        assignment.name = name
        assignment.due_at = due_at
        assignment.points_possible = float(points) if points else None
        assignment.html_url = cell(row, "url") or None
        assignment.updated_at = datetime.utcnow()
        session.flush()
        imported += 1

    session.commit()
    return imported
