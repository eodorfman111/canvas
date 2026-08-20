from datetime import datetime

import httpx
import pytest
import respx

from app.canvas import CanvasClient, parse_next_link
from app.config import Settings
from app.models import Assignment, Course
from app.sync import parse_canvas_datetime, submission_status, sync_all

BASE = "https://canvas.test"
API = f"{BASE}/api/v1"


def make_settings() -> Settings:
    return Settings(canvas_base_url=BASE, canvas_access_token="token", enable_scheduler=False)


def test_parse_next_link():
    header = f'<{API}/courses?page=2>; rel="next", <{API}/courses?page=9>; rel="last"'
    assert parse_next_link(header) == f"{API}/courses?page=2"
    assert parse_next_link('<x>; rel="last"') is None
    assert parse_next_link(None) is None


def test_parse_canvas_datetime_normalizes_to_naive_utc():
    assert parse_canvas_datetime("2026-03-12T04:00:00Z") == datetime(2026, 3, 12, 4, 0)
    assert parse_canvas_datetime("2026-03-12T00:00:00-04:00") == datetime(2026, 3, 12, 4, 0)
    assert parse_canvas_datetime(None) is None
    assert parse_canvas_datetime("not-a-date") is None


@pytest.mark.parametrize(
    ("submission", "expected"),
    [
        ({}, "unsubmitted"),
        ({"workflow_state": "unsubmitted"}, "unsubmitted"),
        ({"workflow_state": "submitted"}, "submitted"),
        ({"workflow_state": "graded"}, "graded"),
        ({"excused": True}, "excused"),
        ({"submitted_at": "2026-03-01T00:00:00Z"}, "submitted"),
    ],
)
def test_submission_status(submission, expected):
    assert submission_status({"submission": submission}) == expected


@respx.mock
@pytest.mark.asyncio
async def test_client_follows_link_header_pagination():
    respx.get(f"{API}/courses", params={"page": "2"}).mock(
        return_value=httpx.Response(200, json=[{"id": 2}])
    )
    respx.get(f"{API}/courses").mock(
        return_value=httpx.Response(
            200,
            json=[{"id": 1}],
            headers={"link": f'<{API}/courses?page=2>; rel="next"'},
        )
    )

    async with CanvasClient(make_settings()) as client:
        courses = await client.get_paginated("/courses")
    assert [c["id"] for c in courses] == [1, 2]


@respx.mock
@pytest.mark.asyncio
async def test_sync_all_upserts_and_is_idempotent(session):
    respx.get(f"{API}/courses").mock(
        return_value=httpx.Response(200, json=[{"id": 101, "name": "Physics"}])
    )
    respx.get(f"{API}/courses/101").mock(
        return_value=httpx.Response(
            200,
            json={
                "id": 101,
                "name": "Physics",
                "course_code": "PHY101",
                "syllabus_body": "<p>Read chapter 1</p>",
                "term": {"name": "Spring 2026"},
            },
        )
    )
    respx.get(f"{API}/courses/101/assignments").mock(
        return_value=httpx.Response(
            200,
            json=[
                {
                    "id": 501,
                    "name": "Lab 1",
                    "due_at": "2026-03-12T04:00:00Z",
                    "points_possible": 20,
                    "html_url": f"{BASE}/courses/101/assignments/501",
                    "submission": {"workflow_state": "unsubmitted"},
                }
            ],
        )
    )
    respx.get(f"{API}/users/self/todo").mock(
        return_value=httpx.Response(200, json=[{"assignment": {"id": 501}}])
    )

    settings = make_settings()
    first = await sync_all(session, settings)
    assert (first.courses, first.assignments) == (1, 1)

    await sync_all(session, settings)

    courses = session.query(Course).all()
    assignments = session.query(Assignment).all()
    assert len(courses) == 1
    assert len(assignments) == 1
    assert courses[0].syllabus_body == "<p>Read chapter 1</p>"
    assert courses[0].term == "Spring 2026"
    assert assignments[0].due_at == datetime(2026, 3, 12, 4, 0)
    assert assignments[0].is_todo is True
