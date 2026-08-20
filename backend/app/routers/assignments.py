from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.brief import effective_buffer_days, get_or_create_settings, to_out
from app.db import get_session
from app.models import Assignment
from app.schemas import AssignmentOut

router = APIRouter(prefix="/assignments", tags=["assignments"])


@router.get("/{assignment_id}", response_model=AssignmentOut)
def get_assignment(assignment_id: int, session: Session = Depends(get_session)) -> AssignmentOut:
    assignment = session.get(Assignment, assignment_id)
    if assignment is None:
        raise HTTPException(status_code=404, detail="Assignment not found")
    user_settings = get_or_create_settings(session)
    buffer_days = effective_buffer_days(assignment.course, user_settings)
    return to_out(assignment, assignment.course, buffer_days)
