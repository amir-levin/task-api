"""End-to-end tests for the MCP server, run in-process against the real FastAPI app.

The `client` fixture (tests/conftest.py) installs the in-memory DB override, so
the real tasks.db is never touched and no uvicorn process is needed.
"""

from datetime import date, timedelta

import httpx2
import pytest
from mcp import Client

from app.main import app
from mcp_server.server import create_server


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
async def mcp(client):
    async with httpx2.AsyncClient(
        transport=httpx2.ASGITransport(app=app), base_url="http://test"
    ) as http:
        async with Client(create_server(http)) as session:
            yield session


async def call(session, tool, **arguments):
    result = await session.call_tool(tool, arguments)
    assert not result.is_error, result.content
    data = result.structured_content
    return data["result"] if isinstance(data, dict) and set(data) == {"result"} else data


async def call_error(session, tool, **arguments) -> str:
    result = await session.call_tool(tool, arguments)
    assert result.is_error
    return " ".join(block.text for block in result.content)


pytestmark = pytest.mark.anyio


async def test_lists_the_four_tools(mcp):
    tools = (await mcp.list_tools()).tools
    assert {t.name for t in tools} == {"list_tasks", "create_task", "update_task", "delete_task"}


async def test_create_then_list(mcp):
    assert await call(mcp, "list_tasks") == []

    task = await call(mcp, "create_task", title="Buy milk", description="2 liters", priority=85)

    assert task["title"] == "Buy milk"
    assert task["priority"] == {"level": "high", "value": 85}
    assert await call(mcp, "list_tasks") == [task]


async def test_list_returns_every_page(mcp):
    for i in range(105):
        await call(mcp, "create_task", title=f"Task {i}")

    tasks = await call(mcp, "list_tasks")

    assert len(tasks) == 105
    assert [t["title"] for t in tasks] == [f"Task {i}" for i in range(105)]


async def test_list_filters_by_done(mcp):
    open_task = await call(mcp, "create_task", title="Open")
    done_task = await call(mcp, "create_task", title="Done", done=True)

    assert await call(mcp, "list_tasks", done=True) == [done_task]
    assert await call(mcp, "list_tasks", done=False) == [open_task]


async def test_update_changes_only_given_fields(mcp):
    task = await call(mcp, "create_task", title="Old", description="keep me", priority=10)

    updated = await call(mcp, "update_task", task_id=task["id"], title="New", done=True)

    assert updated["title"] == "New"
    assert updated["done"] is True
    assert updated["description"] == "keep me"
    assert updated["priority"]["value"] == 10


async def test_update_can_clear_description(mcp):
    task = await call(mcp, "create_task", title="T", description="remove me")

    updated = await call(mcp, "update_task", task_id=task["id"], clear_description=True)

    assert updated["description"] is None


async def test_update_without_fields_is_rejected(mcp):
    task = await call(mcp, "create_task", title="T")

    assert "Nothing to update" in await call_error(mcp, "update_task", task_id=task["id"])


async def test_delete_removes_task(mcp):
    task = await call(mcp, "create_task", title="T")

    assert await call(mcp, "delete_task", task_id=task["id"]) == f"Deleted task {task['id']}."
    assert await call(mcp, "list_tasks") == []


@pytest.mark.parametrize(
    ("tool", "arguments"),
    [("update_task", {"title": "x"}), ("delete_task", {})],
)
async def test_unknown_id_reports_not_found(mcp, tool, arguments):
    message = await call_error(mcp, tool, task_id=999, **arguments)

    assert "404" in message
    assert "not found" in message.lower()


@pytest.mark.parametrize("priority", [-1, 101])
async def test_out_of_range_priority_is_rejected_not_clamped(mcp, priority):
    await call_error(mcp, "create_task", title="T", priority=priority)

    assert await call(mcp, "list_tasks") == []


async def test_unreachable_api_gives_clear_error():
    def refuse(request):
        raise httpx2.ConnectError("connection refused", request=request)

    async with httpx2.AsyncClient(
        transport=httpx2.MockTransport(refuse), base_url="http://localhost:8000"
    ) as http:
        async with Client(create_server(http)) as session:
            message = await call_error(session, "list_tasks")

    assert "not reachable at http://localhost:8000" in message
    assert "uvicorn" in message


async def test_create_task_due_date(mcp):
    default = await call(mcp, "create_task", title="Default")
    explicit = await call(mcp, "create_task", title="Explicit", due_date="2027-01-15")

    created = default["created_at"][:10]
    assert default["due_date"] == (date.fromisoformat(created) + timedelta(days=7)).isoformat()
    assert explicit["due_date"] == "2027-01-15"


async def test_update_task_due_date(mcp):
    task = await call(mcp, "create_task", title="T", priority=20)

    updated = await call(mcp, "update_task", task_id=task["id"], due_date="2027-02-01")

    assert updated["due_date"] == "2027-02-01"
    assert updated["title"] == "T"
    assert updated["priority"]["value"] == 20


async def test_invalid_due_date_is_rejected(mcp):
    await call_error(mcp, "create_task", title="T", due_date="2026-02-30")

    assert await call(mcp, "list_tasks") == []
