from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.brief import effective_buffer_days, get_or_create_settings, to_out
from app.db import get_session
from app.models import Assignment
from app.schemas import AssignmentOut, CompletionUpdate

router = APIRouter(prefix="/assignments", tags=["assignments"])


def _load(session: Session, assignment_id: int) -> Assignment:
    assignment = session.get(Assignment, assignment_id)
    if assignment is None:
        raise HTTPException(status_code=404, detail="Assignment not found")
    return assignment


def _render(session: Session, assignment: Assignment) -> AssignmentOut:
    buffer_days = effective_buffer_days(assignment.course, get_or_create_settings(session))
    return to_out(assignment, assignment.course, buffer_days)


@router.get("/{assignment_id}", response_model=AssignmentOut)
def get_assignment(assignment_id: int, session: Session = Depends(get_session)) -> AssignmentOut:
    return _render(session, _load(session, assignment_id))


@router.patch("/{assignment_id}/completion", response_model=AssignmentOut)
def set_completion(
    assignment_id: int,
    payload: CompletionUpdate,
    session: Session = Depends(get_session),
) -> AssignmentOut:
    """Mark an item done by hand — needed for calendar-feed and CSV items, which carry
    no submission state from Canvas."""
    assignment = _load(session, assignment_id)
    assignment.manually_completed = payload.manually_completed
    session.commit()
    return _render(session, assignment)
