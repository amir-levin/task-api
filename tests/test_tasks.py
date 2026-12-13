from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy import create_engine, inspect, text

from app.database import add_missing_columns
from app.models import default_due_date


def create(client, **fields):
    payload = {"title": "Write tests", **fields}
    response = client.post("/tasks", json=payload)
    assert response.status_code == 201
    return response.json()


def test_create_task(client):
    response = client.post("/tasks", json={"title": "Buy milk", "description": "2 liters"})

    assert response.status_code == 201
    data = response.json()
    assert data["id"] > 0
    assert data["title"] == "Buy milk"
    assert data["description"] == "2 liters"
    assert data["done"] is False
    assert data["created_at"].endswith(("Z", "+00:00"))


def test_create_task_requires_title(client):
    assert client.post("/tasks", json={}).status_code == 422
    assert client.post("/tasks", json={"title": ""}).status_code == 422


def test_list_tasks(client):
    assert client.get("/tasks").json() == []

    first = create(client, title="First")
    second = create(client, title="Second")

    response = client.get("/tasks")
    assert response.status_code == 200
    assert [t["id"] for t in response.json()] == [first["id"], second["id"]]


def test_list_tasks_filter_by_done(client):
    create(client, title="Open")
    finished = create(client, title="Finished", done=True)

    done_tasks = client.get("/tasks", params={"done": True}).json()
    open_tasks = client.get("/tasks", params={"done": False}).json()

    assert [t["id"] for t in done_tasks] == [finished["id"]]
    assert [t["title"] for t in open_tasks] == ["Open"]


def test_list_tasks_pagination(client):
    for i in range(5):
        create(client, title=f"Task {i}")

    page = client.get("/tasks", params={"skip": 2, "limit": 2}).json()
    assert [t["title"] for t in page] == ["Task 2", "Task 3"]


def test_get_task(client):
    task = create(client)

    response = client.get(f"/tasks/{task['id']}")
    assert response.status_code == 200
    assert response.json() == task


def test_get_missing_task_returns_404(client):
    response = client.get("/tasks/999")
    assert response.status_code == 404
    assert response.json() == {"detail": "Task not found"}


def test_update_task_partially(client):
    task = create(client, title="Old title", description="Keep me")

    response = client.patch(f"/tasks/{task['id']}", json={"done": True})

    assert response.status_code == 200
    data = response.json()
    assert data["done"] is True
    assert data["title"] == "Old title"
    assert data["description"] == "Keep me"


def test_update_marks_done_task_as_not_done(client):
    task = create(client, title="Buy milk", done=True)

    response = client.patch(f"/tasks/{task['id']}", json={"done": False})

    assert response.status_code == 200
    assert response.json()["done"] is False
    assert client.get(f"/tasks/{task['id']}").json()["done"] is False


def test_update_task_rejects_null_title(client):
    task = create(client)
    response = client.patch(f"/tasks/{task['id']}", json={"title": None})
    assert response.status_code == 422


def test_update_task_rejects_null_done(client):
    task = create(client, done=True)

    response = client.patch(f"/tasks/{task['id']}", json={"done": None})

    assert response.status_code == 422
    assert client.get(f"/tasks/{task['id']}").json()["done"] is True


def test_update_missing_task_returns_404(client):
    response = client.patch("/tasks/999", json={"done": True})
    assert response.status_code == 404


def test_delete_task(client):
    task = create(client)

    response = client.delete(f"/tasks/{task['id']}")
    assert response.status_code == 204
    assert client.get(f"/tasks/{task['id']}").status_code == 404


def test_delete_missing_task_returns_404(client):
    assert client.delete("/tasks/999").status_code == 404


# --- Priority ---------------------------------------------------------------


def test_priority_defaults_to_zero_low(client):
    task = create(client)
    assert task["priority"] == {"level": "low", "value": 0}


@pytest.mark.parametrize(
    ("value", "level"),
    [(0, "low"), (39, "low"), (40, "medium"), (60, "medium"), (79, "medium"), (80, "high"), (85, "high"), (100, "high")],
)
def test_priority_level_boundaries(client, value, level):
    task = create(client, priority=value)
    assert task["priority"] == {"level": level, "value": value}


@pytest.mark.parametrize("value", [-1, 101, 1000, "abc", None])
def test_create_rejects_invalid_priority(client, value):
    response = client.post("/tasks", json={"title": "x", "priority": value})
    assert response.status_code == 422


def test_update_priority(client):
    task = create(client, title="Keep me", priority=10)

    response = client.patch(f"/tasks/{task['id']}", json={"priority": 85})

    assert response.status_code == 200
    data = response.json()
    assert data["priority"] == {"level": "high", "value": 85}
    assert data["title"] == "Keep me"


def test_update_without_priority_keeps_it(client):
    task = create(client, priority=60)
    data = client.patch(f"/tasks/{task['id']}", json={"done": True}).json()
    assert data["priority"] == {"level": "medium", "value": 60}


@pytest.mark.parametrize("value", [-1, 101, None])
def test_update_rejects_invalid_priority(client, value):
    task = create(client, priority=50)
    response = client.patch(f"/tasks/{task['id']}", json={"priority": value})
    assert response.status_code == 422
    assert client.get(f"/tasks/{task['id']}").json()["priority"]["value"] == 50


def test_get_and_list_include_priority(client):
    task = create(client, priority=60)

    one = client.get(f"/tasks/{task['id']}").json()
    listed = client.get("/tasks").json()

    assert one["priority"] == {"level": "medium", "value": 60}
    assert listed[0]["priority"] == {"level": "medium", "value": 60}


def test_add_missing_columns_upgrades_old_database(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'old.db'}")
    with engine.begin() as connection:
        # The table as it looked before priority existed.
        connection.execute(text(
            "CREATE TABLE tasks (id INTEGER PRIMARY KEY, title VARCHAR(200) NOT NULL, "
            "description TEXT, done BOOLEAN NOT NULL, created_at DATETIME NOT NULL)"
        ))
        connection.execute(text(
            "INSERT INTO tasks (title, done, created_at) VALUES ('Old task', 0, '2026-01-01 00:00:00')"
        ))

    add_missing_columns(engine)
    add_missing_columns(engine)  # running it again must be harmless

    assert "priority" in {c["name"] for c in inspect(engine).get_columns("tasks")}
    with engine.connect() as connection:
        assert connection.execute(text("SELECT priority FROM tasks")).scalar_one() == 0
    engine.dispose()


# --- due_date ---


def test_due_date_defaults_to_one_week_after_creation(client):
    task = create(client)

    created = datetime.fromisoformat(task["created_at"]).astimezone(UTC).date()
    assert task["due_date"] == (created + timedelta(days=7)).isoformat()


@pytest.mark.parametrize(
    ("created_at", "due"),
    [
        (datetime(2026, 12, 10, 9, 0, tzinfo=UTC), date(2026, 12, 17)),  # the example
        (datetime(2026, 12, 28, 12, 0, tzinfo=UTC), date(2027, 1, 4)),  # year rollover
        (datetime(2028, 2, 25, 12, 0, tzinfo=UTC), date(2028, 3, 3)),  # leap year
        (datetime(2026, 12, 10, 23, 59, tzinfo=UTC), date(2026, 12, 17)),  # end of UTC day
    ],
)
def test_default_due_date(created_at, due):
    assert default_due_date(created_at) == due


def test_create_with_explicit_due_date(client):
    task = create(client, due_date="2027-01-15")

    assert task["due_date"] == "2027-01-15"
    assert client.get(f"/tasks/{task['id']}").json()["due_date"] == "2027-01-15"


def test_create_accepts_past_due_date(client):
    assert create(client, due_date="2020-01-01")["due_date"] == "2020-01-01"


@pytest.mark.parametrize("value", [None, "not-a-date", "2026-02-30", "2026-12-17T10:30:00"])
def test_create_rejects_invalid_due_date(client, value):
    response = client.post("/tasks", json={"title": "T", "due_date": value})

    assert response.status_code == 422
    assert client.get("/tasks").json() == []


def test_update_due_date(client):
    task = create(client, title="Keep", priority=50)

    response = client.patch(f"/tasks/{task['id']}", json={"due_date": "2027-02-01"})

    assert response.status_code == 200
    data = response.json()
    assert data["due_date"] == "2027-02-01"
    assert data["title"] == "Keep"
    assert data["priority"]["value"] == 50


def test_update_without_due_date_keeps_it(client):
    task = create(client, due_date="2027-01-15")

    data = client.patch(f"/tasks/{task['id']}", json={"title": "Renamed"}).json()

    assert data["due_date"] == "2027-01-15"


@pytest.mark.parametrize("value", [None, "not-a-date", "2026-02-30"])
def test_update_rejects_invalid_due_date(client, value):
    task = create(client, due_date="2027-01-15")

    response = client.patch(f"/tasks/{task['id']}", json={"due_date": value})

    assert response.status_code == 422
    assert client.get(f"/tasks/{task['id']}").json()["due_date"] == "2027-01-15"


def test_update_due_date_of_missing_task_returns_404(client):
    response = client.patch("/tasks/999", json={"due_date": "2027-01-15"})

    assert response.status_code == 404


def test_get_and_list_include_due_date(client):
    task = create(client, due_date="2027-03-01")

    assert client.get(f"/tasks/{task['id']}").json()["due_date"] == "2027-03-01"
    assert [t["due_date"] for t in client.get("/tasks").json()] == ["2027-03-01"]


def test_add_missing_columns_backfills_due_date(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'old.db'}")
    with engine.begin() as connection:
        # The table as it looked before due_date existed.
        connection.execute(text(
            "CREATE TABLE tasks (id INTEGER PRIMARY KEY, title VARCHAR(200) NOT NULL, "
            "description TEXT, done BOOLEAN NOT NULL, priority INTEGER NOT NULL DEFAULT 0, "
            "created_at DATETIME NOT NULL)"
        ))
        connection.execute(text(
            "INSERT INTO tasks (title, done, created_at) VALUES "
            "('A', 0, '2026-12-10 09:15:00.123456'), ('B', 0, '2026-12-28 23:00:00')"
        ))

    add_missing_columns(engine)
    add_missing_columns(engine)  # running it again must be harmless

    with engine.connect() as connection:
        rows = connection.execute(text("SELECT due_date FROM tasks ORDER BY id")).scalars().all()
    assert rows == ["2026-12-17", "2027-01-04"]
    engine.dispose()
