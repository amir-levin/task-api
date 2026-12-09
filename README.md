# Task API

[![Tests](https://github.com/amir-levin/task-api/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/amir-levin/task-api/actions/workflows/tests.yml)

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

## MCP server

`mcp_server/server.py` is an [MCP](https://modelcontextprotocol.io) server that lets Claude manage tasks through this API. It has four tools: `list_tasks`, `create_task`, `update_task` and `delete_task`. It talks to the API over HTTP (`TASK_API_URL`, default `http://localhost:8000`), so the API must be running.

Register it with Claude Code:

```bash
claude mcp add task-api -e TASK_API_URL=http://localhost:8000 -- \
  "$PWD/.venv/bin/python" "$PWD/mcp_server/server.py"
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
├── mcp_server/
│   └── server.py        # MCP server (stdio) that calls the API
├── tests/
│   ├── conftest.py      # Test client with an in-memory database
│   ├── test_tasks.py    # API tests
│   └── test_mcp_server.py # MCP tool tests
├── requirements.txt     # Runtime dependencies
├── requirements-mcp.txt # MCP server dependencies
├── requirements-dev.txt # Runtime, MCP and test dependencies
└── pyproject.toml       # Project metadata and pytest config
```
