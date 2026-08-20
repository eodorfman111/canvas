from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class Course(Base):
    __tablename__ = "courses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    canvas_course_id: Mapped[int | None] = mapped_column(
        Integer, unique=True, index=True, nullable=True
    )
    name: Mapped[str] = mapped_column(String(512))
    course_code: Mapped[str | None] = mapped_column(String(128), nullable=True)
    syllabus_body: Mapped[str | None] = mapped_column(Text, nullable=True)
    term: Mapped[str | None] = mapped_column(String(128), nullable=True)
    buffer_days_override: Mapped[int | None] = mapped_column(Integer, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    assignments: Mapped[list["Assignment"]] = relationship(
        back_populates="course", cascade="all, delete-orphan"
    )


class Assignment(Base):
    __tablename__ = "assignments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    # Stable key across syncs. Canvas API items use "canvas-assignment-<id>", calendar-feed
    # items reuse the VEVENT UID, and imported rows get a hash of course + name + due date.
    external_uid: Mapped[str] = mapped_column(String(256), unique=True, index=True)
    canvas_assignment_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    source: Mapped[str] = mapped_column(String(16), default="canvas_api")
    # "assignment" is deadline work; "event" is a class meeting or other calendar entry, which
    # shows on the calendar but is never something to do.
    kind: Mapped[str] = mapped_column(String(16), default="assignment", index=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(512))
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    due_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, index=True)
    points_possible: Mapped[float | None] = mapped_column(Float, nullable=True)
    html_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    submission_status: Mapped[str] = mapped_column(String(32), default="unsubmitted")
    # Feed and CSV sources carry no submission state, so the user marks those done by hand.
    manually_completed: Mapped[bool] = mapped_column(Boolean, default=False)
    is_todo: Mapped[bool] = mapped_column(Boolean, default=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    course: Mapped[Course] = relationship(back_populates="assignments")


class UserSettings(Base):
    """Single-row settings table for the MVP's single user."""

    __tablename__ = "user_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    buffer_days: Mapped[int] = mapped_column(Integer, default=2)
    # Canvas "Calendar Feed" URL: a per-user secret .ics link that needs no access token.
    ics_feed_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    notification_time: Mapped[str] = mapped_column(String(5), default="07:00")
    notifications_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class PushSubscription(Base):
    __tablename__ = "push_subscriptions"
    __table_args__ = (UniqueConstraint("endpoint"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    endpoint: Mapped[str] = mapped_column(String(1024))
    p256dh: Mapped[str] = mapped_column(String(256))
    auth: Mapped[str] = mapped_column(String(256))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
