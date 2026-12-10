# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

```bash
source .venv/bin/activate                # venv lives in .venv
pip install -r requirements-dev.txt      # runtime + test deps
uvicorn app.main:app --reload            # serve at http://localhost:8000 (Swagger UI at /docs)
pytest -v                                # all tests
pytest tests/test_tasks.py::test_update_priority      # one test
pytest -k priority                                    # tests matching a name
```

No linter or formatter is configured. `DATABASE_URL` overrides the default `sqlite:///./tasks.db`.

## Architecture

A FastAPI + SQLAlchemy 2.0 + Pydantic v2 REST API with a single `Task` resource, stored in SQLite.

- `app/main.py` builds the `FastAPI` app. Its `lifespan` hook runs `Base.metadata.create_all` and then `add_missing_columns` when the server starts.
- `app/routers/tasks.py` holds every `/tasks` endpoint. Each one receives its DB session through the `DbSession = Annotated[Session, Depends(get_db)]` dependency. `get_task_or_404` is the shared lookup.
- `app/models.py` is the SQLAlchemy table and `app/schemas.py` is the API's JSON shapes. Keep the two separate. `TaskCreate`, `TaskUpdate` and `TaskRead` intentionally differ from the model. For example, clients can't set `id`/`created_at`, and `priority` is stored as an int but returned as `{"level", "value"}`.

### MCP server

`mcp_server/server.py` (mcp 2.x `MCPServer`, stdio) is only an HTTP client of the API, through `httpx2` and `TASK_API_URL`. It never imports `app`, and it leaves validation to the API. `create_server(http)` takes the HTTP client, so `tests/test_mcp_server.py` injects an `httpx2.ASGITransport` over the app and drives the tools with `mcp.Client` in-process. When you add an API field, also add it to `create_task`/`update_task` there. `update_task` sends only the arguments that were given, and it clears `description` through `clear_description`.

### Conventions that span files

- **No migration tool.** `create_all` never alters an existing table. When you add a column to `Task`, also add it to `add_missing_columns` in `app/database.py` (an `ALTER TABLE ... ADD COLUMN` guarded by an inspector check). Otherwise existing `tasks.db` files will break.
- **PATCH semantics:** `update_task` applies only `payload.model_dump(exclude_unset=True)`. Every `TaskUpdate` field is optional, and non-nullable fields are listed in the `not_null` validator. It rejects an explicit `null` but not an omitted field, because validators don't run on defaults. Add new non-nullable fields to that validator.
- **Reject invalid input, never fix it:** a `priority` outside 0–100 must return `422` (enforced by `Field(ge=0, le=100)` on `TaskCreate`/`TaskUpdate`). Don't clamp it, round it or replace it with a default. Quietly fixing a value hides the mistake from the client.
- **Derived values are computed, not stored:** `priority` level (`<40` low, `40–79` medium, `>=80` high) comes from `priority_level()` inside the `TaskRead` `mode="before"` validator. The same applies to `created_at`: SQLite drops the timezone, so `TaskRead` reattaches UTC.
- **Tests:** the `client` fixture in `tests/conftest.py` swaps `get_db` through `app.dependency_overrides` for an in-memory SQLite DB that uses `StaticPool`. Each test gets a fresh DB, and the real `tasks.db` is never touched. Tests go through HTTP using the `create(client, **fields)` helper in `tests/test_tasks.py`.

## Notes

- `httpx2` in `requirements-dev.txt` is intentional. Don't replace it with `httpx`.
- `main` gets changes through pull requests. Work on a feature branch and push it. A `PreToolUse` hook (`.claude/hooks/block_main_commits.py`, registered in `.claude/settings.json`, tested in `tests/test_block_main_commits.py`) blocks `git commit`/`git push` while on `main`. Switch branches in a separate command before committing.
