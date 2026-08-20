from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field


class CourseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    canvas_course_id: int | None = None
    name: str
    course_code: str | None = None
    term: str | None = None
    buffer_days_override: int | None = None


class CourseSyllabusOut(CourseOut):
    syllabus_body: str | None = None


class AssignmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    canvas_assignment_id: int | None = None
    source: str
    kind: str = "assignment"
    manually_completed: bool
    course_id: int
    course_name: str
    name: str
    description: str | None = None
    due_at: datetime | None = None
    buffered_due_at: datetime | None = None
    buffer_days: int
    points_possible: float | None = None
    html_url: str | None = None
    submission_status: str


class BriefOut(BaseModel):
    generated_for: date
    buffer_days: int
    items: list[AssignmentOut]


class SettingsOut(BaseModel):
    buffer_days: int
    notification_time: str
    notifications_enabled: bool
    last_synced_at: datetime | None = None
    # The feed URL is a bearer-like secret, so only its shape is echoed back.
    ics_feed_configured: bool
    ics_feed_host: str | None = None
    sync_source: str


class SettingsUpdate(BaseModel):
    buffer_days: int | None = Field(default=None, ge=0, le=60)
    notification_time: str | None = Field(default=None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    notifications_enabled: bool | None = None
    # Empty string clears the stored feed URL.
    ics_feed_url: str | None = None


class CompletionUpdate(BaseModel):
    manually_completed: bool


class ImportResult(BaseModel):
    imported: int


class CourseBufferUpdate(BaseModel):
    buffer_days_override: int | None = Field(default=None, ge=0, le=60)


class SyncResult(BaseModel):
    courses: int
    assignments: int
    synced_at: datetime
    source: str = "canvas_api"


class PushKeys(BaseModel):
    p256dh: str
    auth: str


class PushSubscriptionIn(BaseModel):
    endpoint: str
    keys: PushKeys


class PushConfigOut(BaseModel):
    public_key: str
    configured: bool
