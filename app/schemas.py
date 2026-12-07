from datetime import UTC, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class TaskCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str | None = None
    done: bool = False


class TaskUpdate(BaseModel):
    """All fields are optional: only the fields sent by the client are updated."""

    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    done: bool | None = None

    @field_validator("title", "done")
    @classmethod
    def not_null(cls, value):
        # Validators don't run on defaults, so this only rejects an explicit null.
        if value is None:
            raise ValueError("may not be null")
        return value


class TaskRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str | None
    done: bool
    created_at: datetime

    @field_validator("created_at")
    @classmethod
    def assume_utc(cls, value: datetime) -> datetime:
        # SQLite doesn't store timezones; timestamps are always written in UTC.
        return value if value.tzinfo else value.replace(tzinfo=UTC)
