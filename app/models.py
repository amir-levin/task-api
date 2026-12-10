from datetime import UTC, date, datetime, timedelta

from sqlalchemy import Boolean, Date, DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base

DUE_AFTER = timedelta(days=7)


def default_due_date(created_at: datetime) -> date:
    """A task is due one week after the (UTC) day it was created."""
    return created_at.date() + DUE_AFTER


class Task(Base):
    __tablename__ = "tasks"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    done: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    priority: Mapped[int] = mapped_column(
        Integer, default=0, server_default="0", nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )
    # Set by create_task (created_at + 7 days unless the client sends one).
    due_date: Mapped[date] = mapped_column(Date, nullable=False)
