from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_session
from app.models import Course
from app.schemas import CourseBufferUpdate, CourseOut, CourseSyllabusOut

router = APIRouter(prefix="/courses", tags=["courses"])


@router.get("", response_model=list[CourseOut])
def list_courses(session: Session = Depends(get_session)) -> list[Course]:
    return list(session.scalars(select(Course).order_by(Course.name)))


@router.get("/syllabi", response_model=list[CourseSyllabusOut])
def list_syllabi(session: Session = Depends(get_session)) -> list[Course]:
    return list(session.scalars(select(Course).order_by(Course.name)))


@router.get("/{course_id}", response_model=CourseSyllabusOut)
def get_course(course_id: int, session: Session = Depends(get_session)) -> Course:
    course = session.get(Course, course_id)
    if course is None:
        raise HTTPException(status_code=404, detail="Course not found")
    return course


@router.patch("/{course_id}/buffer", response_model=CourseOut)
def set_course_buffer(
    course_id: int,
    payload: CourseBufferUpdate,
    session: Session = Depends(get_session),
) -> Course:
    course = session.get(Course, course_id)
    if course is None:
        raise HTTPException(status_code=404, detail="Course not found")
    course.buffer_days_override = payload.buffer_days_override
    session.commit()
    return course
