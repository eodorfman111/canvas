"""Pulls Canvas data into the local cache. Page loads never hit Canvas directly."""

import logging
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.brief import get_or_create_settings
from app.canvas import CanvasClient, CanvasError
from app.config import Settings
from app.db import SessionLocal
from app.ics import sync_from_feed
from app.models import Assignment, Course
from app.schemas import SyncResult

logger = logging.getLogger(__name__)


def parse_canvas_datetime(value: str | None) -> datetime | None:
    """Canvas returns ISO-8601 UTC timestamps; store them naive-UTC."""
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(timezone.utc).replace(tzinfo=None)
    return parsed


def submission_status(assignment: dict[str, Any]) -> str:
    submission = assignment.get("submission") or {}
    if submission.get("excused"):
        return "excused"
    if submission.get("workflow_state") in {"submitted", "graded", "pending_review"}:
        return "graded" if submission.get("workflow_state") == "graded" else "submitted"
    if submission.get("submitted_at"):
        return "submitted"
    return "unsubmitted"


def _upsert_course(session: Session, payload: dict[str, Any]) -> Course:
    canvas_id = int(payload["id"])
    course = session.scalar(select(Course).where(Course.canvas_course_id == canvas_id))
    if course is None:
        course = Course(
            canvas_course_id=canvas_id, name=payload.get("name") or f"Course {canvas_id}"
        )
        session.add(course)
    course.name = payload.get("name") or course.name
    course.course_code = payload.get("course_code")
    if "syllabus_body" in payload:
        course.syllabus_body = payload.get("syllabus_body")
    term = payload.get("term")
    course.term = term.get("name") if isinstance(term, dict) else payload.get("enrollment_term_id")
    if course.term is not None:
        course.term = str(course.term)
    course.updated_at = datetime.utcnow()
    session.flush()
    return course


def _upsert_assignment(session: Session, course: Course, payload: dict[str, Any]) -> Assignment:
    canvas_id = int(payload["id"])
    assignment = session.scalar(
        select(Assignment).where(Assignment.canvas_assignment_id == canvas_id)
    )
    if assignment is None:
        assignment = Assignment(
            external_uid=f"canvas-assignment-{canvas_id}",
            canvas_assignment_id=canvas_id,
            course_id=course.id,
            name="",
        )
        session.add(assignment)
    assignment.source = "canvas_api"
    assignment.course_id = course.id
    assignment.name = payload.get("name") or f"Assignment {canvas_id}"
    assignment.description = payload.get("description")
    assignment.due_at = parse_canvas_datetime(payload.get("due_at"))
    assignment.points_possible = payload.get("points_possible")
    assignment.html_url = payload.get("html_url")
    assignment.submission_status = submission_status(payload)
    assignment.updated_at = datetime.utcnow()
    session.flush()
    return assignment


async def sync_all(session: Session, settings: Settings) -> SyncResult:
    async with CanvasClient(settings) as client:
        courses = await client.list_active_courses()
        course_count = 0
        assignment_count = 0
        synced_ids: set[int] = set()

        for course_payload in courses:
            if course_payload.get("access_restricted_by_date"):
                continue
            detail = await client.get_course(int(course_payload["id"]))
            course = _upsert_course(session, {**course_payload, **detail})
            course_count += 1

            for assignment_payload in await client.list_assignments(course.canvas_course_id):
                assignment = _upsert_assignment(session, course, assignment_payload)
                synced_ids.add(assignment.canvas_assignment_id)
                assignment_count += 1

        # Cross-check against Canvas's own to-do list so items missing a submission
        # record still surface as outstanding.
        todo_ids = set()
        for item in await client.list_todo():
            assignment_payload = item.get("assignment") or {}
            if "id" in assignment_payload:
                todo_ids.add(int(assignment_payload["id"]))

        for assignment in session.scalars(select(Assignment)):
            assignment.is_todo = assignment.canvas_assignment_id in todo_ids

    synced_at = datetime.utcnow()
    user_settings = get_or_create_settings(session)
    user_settings.last_synced_at = synced_at
    session.commit()
    logger.info("Canvas sync complete: %s courses, %s assignments", course_count, assignment_count)
    return SyncResult(
        courses=course_count,
        assignments=assignment_count,
        synced_at=synced_at,
        source="canvas_api",
    )


def active_source(session: Session, settings: Settings) -> str:
    """API token wins when present; otherwise fall back to the calendar feed."""
    if settings.canvas_access_token:
        return "canvas_api"
    if get_or_create_settings(session).ics_feed_url:
        return "ics"
    return "manual"


async def sync_active_source(session: Session, settings: Settings) -> SyncResult:
    source = active_source(session, settings)
    if source == "canvas_api":
        return await sync_all(session, settings)
    if source == "ics":
        feed_url = get_or_create_settings(session).ics_feed_url
        assert feed_url is not None
        result = await sync_from_feed(session, feed_url)
        result.source = "ics"
        return result
    raise CanvasError(
        "No sync source configured. Add a Canvas calendar feed URL in Settings, "
        "or set CANVAS_ACCESS_TOKEN."
    )


async def run_scheduled_sync(settings: Settings) -> None:
    session = SessionLocal()
    try:
        await sync_active_source(session, settings)
    except CanvasError as exc:
        logger.info("Scheduled sync skipped: %s", exc)
    except Exception:
        logger.exception("Scheduled sync failed")
        session.rollback()
    finally:
        session.close()
