import os
from collections.abc import Iterator

from sqlalchemy import Engine, create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./tasks.db")

# check_same_thread=False lets FastAPI use the SQLite connection across threads.
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def add_missing_columns(engine: Engine) -> None:
    """Add columns that were introduced after a database file was first created.

    create_all() only creates missing tables; it never changes an existing one.
    """
    columns = {column["name"] for column in inspect(engine).get_columns("tasks")}
    with engine.begin() as connection:
        if "priority" not in columns:
            connection.execute(
                text("ALTER TABLE tasks ADD COLUMN priority INTEGER NOT NULL DEFAULT 0")
            )
        if "due_date" not in columns:
            # SQLite can't add a NOT NULL column without a constant default, so the
            # column is nullable here; the backfill fills every existing row and the
            # app always writes one. Keep in step with models.default_due_date.
            connection.execute(text("ALTER TABLE tasks ADD COLUMN due_date DATE"))
            connection.execute(
                text(
                    "UPDATE tasks SET due_date = date(created_at, '+7 days') "
                    "WHERE due_date IS NULL"
                )
            )


def get_db() -> Iterator[Session]:
    """FastAPI dependency that yields a database session per request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
