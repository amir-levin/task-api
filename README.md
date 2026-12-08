# Task API

A simple REST API for managing tasks, built with **FastAPI** and **SQLite**.

## Features

- Create, list, get, update and delete tasks
- Filter tasks by status (`?done=true`) and paginate (`?skip=0&limit=20`)
- Partial updates with `PATCH`: only the fields you send are changed
- Input validation with clear `422` errors, and `404` for unknown tasks
- Interactive API docs (Swagger UI) at `/docs`
- Test suite with pytest, using an isolated in-memory database

## Tech stack

- Python 3.11+
- [FastAPI](https://fastapi.tiangolo.com/) and [Uvicorn](https://www.uvicorn.org/)
- [SQLAlchemy 2.0](https://www.sqlalchemy.org/) with SQLite
- [Pydantic v2](https://docs.pydantic.dev/)
- [pytest](https://docs.pytest.org/)

## Getting started

```bash
# Create and activate a virtual environment
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

# Install dependencies (includes test tools)
pip install -r requirements-dev.txt

# Run the server
uvicorn app.main:app --reload
```

The API runs at <http://localhost:8000>. Open <http://localhost:8000/docs> for interactive documentation.

The database is created automatically as `tasks.db` in the project folder. To use a different file, set `DATABASE_URL`, for example `DATABASE_URL=sqlite:///./dev.db`.

## Data model

| Field         | Type              | Notes                                   |
|---------------|-------------------|-----------------------------------------|
| `id`          | integer           | Assigned automatically                  |
| `title`       | string            | Required, 1–200 characters              |
| `description` | string or null    | Optional                                |
| `done`        | boolean           | Defaults to `false`                     |
| `priority`    | integer 0–100     | Defaults to `0`. Returned as `{"level": ..., "value": ...}`: below 40 is `low`, 40–79 is `medium`, 80 and above is `high`. Values outside 0–100 return `422` |
| `created_at`  | datetime (UTC)    | Set automatically when the task is created |

## Endpoints

| Method   | Path               | Description             | Success |
|----------|--------------------|-------------------------|---------|
| `POST`   | `/tasks`           | Create a task           | `201`   |
| `GET`    | `/tasks`           | List tasks              | `200`   |
| `GET`    | `/tasks/{id}`      | Get one task            | `200`   |
| `PATCH`  | `/tasks/{id}`      | Update some fields      | `200`   |
| `DELETE` | `/tasks/{id}`      | Delete a task           | `204`   |

`GET /tasks` accepts these optional query parameters: `done` (`true`/`false`), `skip` (default `0`) and `limit` (default `100`, maximum `100`).

## Examples

```bash
# Create a task
curl -X POST http://localhost:8000/tasks \
  -H "Content-Type: application/json" \
  -d '{"title": "Buy milk", "description": "2 liters", "priority": 85}'
# {"id":1,"title":"Buy milk","description":"2 liters","done":false,"priority":{"level":"high","value":85},"created_at":"2026-12-07T11:22:53.728247Z"}

# List all tasks
curl http://localhost:8000/tasks

# List only completed tasks
curl "http://localhost:8000/tasks?done=true"

# Get one task
curl http://localhost:8000/tasks/1

# Mark it as done
curl -X PATCH http://localhost:8000/tasks/1 \
  -H "Content-Type: application/json" \
  -d '{"done": true}'

# Delete it
curl -X DELETE http://localhost:8000/tasks/1
```

## Running tests

```bash
pytest -v
```

Each test runs against a fresh in-memory SQLite database, so your `tasks.db` is never touched.

## Project structure

```
task-api/
├── app/
│   ├── main.py          # FastAPI app; creates tables on startup
│   ├── database.py      # Engine, session and get_db dependency
│   ├── models.py        # SQLAlchemy Task model
│   ├── schemas.py       # Pydantic request/response schemas
│   └── routers/
│       └── tasks.py     # /tasks endpoints
├── tests/
│   ├── conftest.py      # Test client with an in-memory database
│   └── test_tasks.py    # API tests
├── requirements.txt     # Runtime dependencies
├── requirements-dev.txt # Runtime and test dependencies
└── pyproject.toml       # Project metadata and pytest config
```
