from datetime import date, datetime

from app.brief import calendar_range, todays_brief, upcoming
from app.models import Assignment, Course, UserSettings

TZ = "America/New_York"
TODAY = date(2026, 3, 10)


def make_course(session, name="Course", override=None, canvas_id=1):
    course = Course(canvas_course_id=canvas_id, name=name, buffer_days_override=override)
    session.add(course)
    session.flush()
    return course


def make_assignment(session, course, name, due_at, status="unsubmitted", canvas_id=None):
    resolved_id = canvas_id or (hash(name) % 1_000_000)
    assignment = Assignment(
        external_uid=f"canvas-assignment-{resolved_id}",
        canvas_assignment_id=resolved_id,
        course_id=course.id,
        name=name,
        due_at=due_at,
        submission_status=status,
    )
    session.add(assignment)
    session.flush()
    return assignment


def test_brief_includes_items_inside_buffer(session):
    session.add(UserSettings(id=1, buffer_days=2))
    course = make_course(session)
    make_assignment(session, course, "Inside buffer", datetime(2026, 3, 12, 4, 0))
    make_assignment(session, course, "Outside buffer", datetime(2026, 3, 20, 4, 0))
    session.commit()

    names = [item.name for item in todays_brief(session, TZ, TODAY)]
    assert names == ["Inside buffer"]


def test_brief_sorted_by_real_due_date(session):
    session.add(UserSettings(id=1, buffer_days=5))
    course = make_course(session)
    make_assignment(session, course, "Later", datetime(2026, 3, 14, 4, 0))
    make_assignment(session, course, "Sooner", datetime(2026, 3, 11, 4, 0))
    session.commit()

    assert [i.name for i in todays_brief(session, TZ, TODAY)] == ["Sooner", "Later"]


def test_brief_excludes_submitted_and_undated(session):
    session.add(UserSettings(id=1, buffer_days=10))
    course = make_course(session)
    make_assignment(session, course, "Submitted", datetime(2026, 3, 12, 4, 0), status="submitted")
    make_assignment(session, course, "Graded", datetime(2026, 3, 12, 4, 0), status="graded")
    make_assignment(session, course, "No due date", None)
    make_assignment(session, course, "Open", datetime(2026, 3, 12, 4, 0))
    session.commit()

    assert [i.name for i in todays_brief(session, TZ, TODAY)] == ["Open"]


def test_brief_includes_overdue_items(session):
    session.add(UserSettings(id=1, buffer_days=0))
    course = make_course(session)
    make_assignment(session, course, "Overdue", datetime(2026, 3, 1, 4, 0))
    session.commit()

    assert [i.name for i in todays_brief(session, TZ, TODAY)] == ["Overdue"]


def test_per_course_override_beats_global_default(session):
    session.add(UserSettings(id=1, buffer_days=1))
    strict = make_course(session, "Strict", override=7, canvas_id=1)
    loose = make_course(session, "Loose", override=None, canvas_id=2)
    make_assignment(session, strict, "Strict work", datetime(2026, 3, 15, 4, 0))
    make_assignment(session, loose, "Loose work", datetime(2026, 3, 15, 4, 0))
    session.commit()

    items = todays_brief(session, TZ, TODAY)
    assert [i.name for i in items] == ["Strict work"]
    assert items[0].buffer_days == 7
    assert items[0].buffered_due_at == datetime(2026, 3, 8, 4, 0)


def test_zero_override_is_respected(session):
    session.add(UserSettings(id=1, buffer_days=30))
    course = make_course(session, override=0)
    make_assignment(session, course, "No buffer", datetime(2026, 3, 15, 4, 0))
    session.commit()

    assert todays_brief(session, TZ, TODAY) == []


def test_upcoming_excludes_today_and_respects_window(session):
    session.add(UserSettings(id=1, buffer_days=0))
    course = make_course(session)
    make_assignment(session, course, "Today", datetime(2026, 3, 10, 12, 0))
    make_assignment(session, course, "In 3 days", datetime(2026, 3, 13, 12, 0))
    make_assignment(session, course, "In 30 days", datetime(2026, 4, 9, 12, 0))
    session.commit()

    assert [i.name for i in upcoming(session, TZ, 7, TODAY)] == ["In 3 days"]


def test_calendar_range_includes_submitted_items(session):
    session.add(UserSettings(id=1, buffer_days=1))
    course = make_course(session)
    make_assignment(session, course, "Done", datetime(2026, 3, 12, 12, 0), status="submitted")
    make_assignment(session, course, "Open", datetime(2026, 3, 13, 12, 0))
    session.commit()

    items = calendar_range(session, date(2026, 3, 1), date(2026, 3, 31), TZ)
    assert [i.name for i in items] == ["Done", "Open"]
