"""Seed the local database with fake courses and assignments.

Useful for developing the UI without a Canvas token:
    python -m scripts.seed_demo
"""

from datetime import datetime, timedelta

from app.db import SessionLocal, init_db
from app.models import Assignment, Course, UserSettings

COURSES = [
    ("Organic Chemistry II", "CHM2211", 501),
    ("Data Structures", "COP3530", 502),
    ("American Literature", "AML2020", 503),
]

ASSIGNMENTS = [
    (501, "Problem Set 7", 1, 25.0, "unsubmitted"),
    (501, "Lab Report: Aldol Condensation", 4, 50.0, "unsubmitted"),
    (502, "Project 3 — Graph Algorithms", 2, 100.0, "unsubmitted"),
    (502, "Quiz 5", 9, 20.0, "unsubmitted"),
    (503, "Essay Draft", 3, 40.0, "unsubmitted"),
    (503, "Reading Response 4", -2, 10.0, "unsubmitted"),
    (503, "Reading Response 3", -9, 10.0, "graded"),
]


def main() -> None:
    init_db()
    session = SessionLocal()
    now = datetime.utcnow()
    try:
        settings = session.get(UserSettings, 1) or UserSettings(id=1)
        settings.buffer_days = 3
        session.merge(settings)

        by_canvas_id: dict[int, Course] = {}
        for name, code, canvas_id in COURSES:
            course = Course(
                canvas_course_id=canvas_id,
                name=name,
                course_code=code,
                term="Spring 2026",
                syllabus_body=f"<p>{name} syllabus. Weekly readings, two midterms, one final.</p>",
            )
            session.merge(course)
            session.flush()
            by_canvas_id[canvas_id] = (
                session.query(Course).filter_by(canvas_course_id=canvas_id).one()
            )

        for index, (course_canvas_id, title, days, points, status) in enumerate(ASSIGNMENTS):
            course = by_canvas_id[course_canvas_id]
            session.merge(
                Assignment(
                    external_uid=f"canvas-assignment-{9000 + index}",
                    canvas_assignment_id=9000 + index,
                    course_id=course.id,
                    name=title,
                    description=f"<p>Complete {title} for {course.name}.</p>",
                    due_at=now + timedelta(days=days),
                    points_possible=points,
                    html_url=f"https://canvas.example.edu/courses/{course_canvas_id}/assignments",
                    submission_status=status,
                )
            )
        session.commit()
        print(f"Seeded {len(COURSES)} courses and {len(ASSIGNMENTS)} assignments.")
    finally:
        session.close()


if __name__ == "__main__":
    main()
