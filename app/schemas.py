from datetime import UTC, date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

PriorityLevel = Literal["low", "medium", "high"]


def priority_level(value: int) -> PriorityLevel:
    """Turn a priority number (0-100) into its level name."""
    if value >= 80:
        return "high"
    if value >= 40:
        return "medium"
    return "low"


class TaskCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str | None = None
    done: bool = False
    priority: int = Field(default=0, ge=0, le=100)
    # Omitted: the server sets it to 7 days after creation.
    due_date: date | None = None

    @field_validator("due_date")
    @classmethod
    def not_null(cls, value):
        # Validators don't run on defaults, so this only rejects an explicit null.
        if value is None:
            raise ValueError("may not be null")
        return value


class TaskUpdate(BaseModel):
    """All fields are optional: only the fields sent by the client are updated."""

    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    done: bool | None = None
    priority: int | None = Field(default=None, ge=0, le=100)
    due_date: date | None = None

    @field_validator("title", "done", "priority", "due_date")
    @classmethod
    def not_null(cls, value):
        # Validators don't run on defaults, so this only rejects an explicit null.
        if value is None:
            raise ValueError("may not be null")
        return value


class PriorityRead(BaseModel):
    level: PriorityLevel
    value: int


class TaskRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str | None
    done: bool
    priority: PriorityRead
    created_at: datetime
    due_date: date

    @field_validator("priority", mode="before")
    @classmethod
    def expand_priority(cls, value):
        # The database stores only the number; the level is derived from it.
        if isinstance(value, int):
            return {"level": priority_level(value), "value": value}
        return value

    @field_validator("created_at")
    @classmethod
    def assume_utc(cls, value: datetime) -> datetime:
        # SQLite doesn't store timezones; timestamps are always written in UTC.
        return value if value.tzinfo else value.replace(tzinfo=UTC)
