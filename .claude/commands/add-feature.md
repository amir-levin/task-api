---
description: Plan, build, test and open a PR for a new task-api feature
argument-hint: <feature description>
---

Build this feature for task-api: $ARGUMENTS

If no feature description was given, ask me for one and stop.

## 1. Plan first — no code until I approve
Enter plan mode (EnterPlanMode) before doing anything else. Read the relevant code and CLAUDE.md, then write a plan covering:
- the files to change (models, schemas, router, database migration helper, MCP server, tests)
- API changes (request/response shapes, status codes)
- the tests you'll add, including edge cases
- the branch name you'll use (`feature/<short-kebab-name>`)

Present it with ExitPlanMode and wait for my approval. Do not edit any file until I approve.

## 2. Create the branch
From an up-to-date `main`: `git switch main && git pull && git switch -c feature/<short-kebab-name>`.
If the working tree is dirty, stop and ask me.

## 3. Implement the plan
Follow the CLAUDE.md conventions, in particular:
- new `Task` column → also add it to `add_missing_columns` in `app/database.py`
- new non-nullable `TaskUpdate` field → add it to the `not_null` validator
- reject invalid input with 422; never clamp, round or default it
- derived values are computed in `TaskRead`, not stored
- new API field → also add it to `create_task`/`update_task` in `mcp_server/server.py`

If something in the plan turns out to be wrong, tell me before departing from it.

## 4. Tests
Add tests in `tests/` through HTTP, using the `client` fixture and the `create(client, **fields)` helper. Cover the happy path and edge cases: boundary values, invalid input (422), missing/explicit-null fields on PATCH, unknown ids (404), and the MCP tools if they changed (`tests/test_mcp_server.py`).

Run `source .venv/bin/activate && pytest -v`. Fix failures until the whole suite passes; show me the final result.

## 5. Manual check
Remind me to check the feature by hand: run `uvicorn app.main:app --reload` and open http://localhost:8000/docs, listing the specific endpoints and example payloads to try. Wait for me to confirm before committing.

## 6. Commit, push, PR
- Commit with a clear imperative message describing the feature.
- `git push -u origin <branch>`
- `gh pr create --base main` with a title and a body that summarizes the change, the tests added, and how to verify it on /docs.

Give me the PR URL.
