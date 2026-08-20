from datetime import datetime

from sqlalchemy import select

from app.brief import calendar_range, get_or_create_settings, todays_brief
from app.ics import parse_ics, parse_ics_datetime, split_summary, upsert_events
from app.importer import ImportError_, import_csv
from app.models import Assignment, Course

FEED = """BEGIN:VCALENDAR
VERSION:2.0
BEGIN:VEVENT
DTSTAMP:20260301T120000Z
UID:event-assignment-4711@school.instructure.com
DTSTART:20260312T035900Z
SUMMARY:Problem Set 4 [CHEM2211]
DESCRIPTION:Submit the full write-up\\nincluding mechanisms
URL:https://school.instructure.com/courses/12/assignments/4711
END:VEVENT
BEGIN:VEVENT
UID:event-calendar-event-99@school.instructure.com
DTSTART;VALUE=DATE:20260315
SUMMARY:Reading Response [American Literature]
END:VEVENT
BEGIN:VEVENT
UID:event-assignment-4712@school.instructure.com
DTSTART:20260320T235900Z
SUMMARY:Lab Notebook
 Check
END:VEVENT
END:VCALENDAR
"""


def test_parse_ics_extracts_events_with_folding_and_escapes():
    events = parse_ics(FEED)

    assert [event.summary for event in events] == [
        "Problem Set 4 [CHEM2211]",
        "Reading Response [American Literature]",
        "Lab NotebookCheck",
    ]
    assert events[0].due_at == datetime(2026, 3, 12, 3, 59)
    assert events[0].url == "https://school.instructure.com/courses/12/assignments/4711"
    assert events[0].description == "Submit the full write-up\nincluding mechanisms"
    # VALUE=DATE events have no time, so they land at end of day.
    assert events[1].due_at == datetime(2026, 3, 15, 23, 59)


def test_parse_ics_datetime_handles_floating_and_invalid():
    assert parse_ics_datetime("20260312T140000") == datetime(2026, 3, 12, 14, 0)
    assert parse_ics_datetime("not-a-date") is None


def test_split_summary_pulls_course_label():
    assert split_summary("Problem Set 4 [CHEM2211]") == ("Problem Set 4", "CHEM2211")
    assert split_summary("Untitled event") == ("Untitled event", None)


def test_split_summary_falls_back_to_course_code_prefix():
    summary = "COP4600-0647,1089 - Operating Systems"
    assert split_summary(summary) == (summary, "COP4600")


def test_class_meetings_are_events_not_todo_items(session):
    upsert_events(session, parse_ics(FEED))
    session.commit()
    settings = get_or_create_settings(session)
    settings.buffer_days = 0
    session.commit()

    meeting = session.scalar(
        select(Assignment).where(Assignment.external_uid.like("event-calendar-event-%"))
    )
    assert meeting.kind == "event"

    # Its buffered date is inside the window, but a class meeting is never something to do.
    day = datetime(2026, 3, 15).date()
    assert meeting.name not in [
        item.name for item in todays_brief(session, today=day, tz_name="UTC")
    ]
    assert meeting.name in [item.name for item in calendar_range(session, day, day, tz_name="UTC")]


def test_upsert_events_is_idempotent_and_links_courses(session):
    events = parse_ics(FEED)

    assert upsert_events(session, events) == 3
    session.commit()
    assert upsert_events(session, parse_ics(FEED)) == 3
    session.commit()

    assignments = list(session.scalars(select(Assignment)))
    assert len(assignments) == 3
    by_name = {a.name: a for a in assignments}
    assert by_name["Problem Set 4"].canvas_assignment_id == 4711
    assert by_name["Problem Set 4"].course.name == "CHEM2211"
    assert by_name["Problem Set 4"].source == "ics"
    # Events without a [Course] suffix are still kept, under a catch-all course.
    assert by_name["Lab NotebookCheck"].course.name == "Unfiled"
    assert len(list(session.scalars(select(Course)))) == 3


def test_feed_items_appear_in_todays_brief_until_marked_done(session):
    upsert_events(session, parse_ics(FEED))
    session.commit()
    settings = get_or_create_settings(session)
    settings.buffer_days = 3
    session.commit()

    items = todays_brief(session, today=datetime(2026, 3, 10).date(), tz_name="UTC")
    assert [item.name for item in items] == ["Problem Set 4"]

    session.scalar(
        select(Assignment).where(Assignment.canvas_assignment_id == 4711)
    ).manually_completed = True
    session.commit()

    assert todays_brief(session, today=datetime(2026, 3, 10).date(), tz_name="UTC") == []


CSV_CONTENT = """course,name,due_at,points_possible,url
Data Structures,Heap lab,2026-04-02T23:59,25,https://school.instructure.com/x
Data Structures,Reading quiz,2026-04-05,10,
,Skipped row,2026-04-06,,
"""


def test_import_csv_creates_courses_and_is_idempotent(session):
    assert import_csv(session, CSV_CONTENT) == 2
    assert import_csv(session, CSV_CONTENT) == 2

    assignments = list(session.scalars(select(Assignment)))
    assert len(assignments) == 2
    assert len(list(session.scalars(select(Course)))) == 1
    quiz = next(a for a in assignments if a.name == "Reading quiz")
    assert quiz.due_at == datetime(2026, 4, 5, 23, 59)
    assert quiz.source == "manual"
    assert quiz.html_url is None


def test_import_csv_rejects_bad_input(session):
    try:
        import_csv(session, "name,due_at\nEssay,2026-04-01\n")
    except ImportError_ as exc:
        assert "course" in str(exc)
    else:
        raise AssertionError("expected missing-column error")

    try:
        import_csv(session, "course,name,due_at\nEnglish,Essay,next tuesday\n")
    except ImportError_ as exc:
        assert "next tuesday" in str(exc)
    else:
        raise AssertionError("expected due-date error")
