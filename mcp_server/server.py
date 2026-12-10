"""MCP server that lets Claude manage tasks through the task API's HTTP endpoints.

It is only a client of the API: it never imports `app`, and every rule
(priority 0-100, PATCH semantics, 404s) is enforced by the API itself.

Run it over stdio:  python mcp_server/server.py
Set TASK_API_URL to point at a different API (default http://localhost:8000).
"""

import os
from datetime import date
from typing import Annotated, Any

import httpx2
from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import Field

API_URL = os.environ.get("TASK_API_URL", "http://localhost:8000")
PAGE_SIZE = 100  # the API's maximum `limit` for GET /tasks

TaskId = Annotated[int, Field(description="The task's id, as returned by list_tasks.")]
Priority = Annotated[int, Field(ge=0, le=100, description="0-100: <40 low, 40-79 medium, >=80 high.")]
DueDate = Annotated[date, Field(description="Due date, YYYY-MM-DD.")]


def create_server(http: httpx2.AsyncClient) -> MCPServer:
    """Build the MCP server; `http` must have the API's base_url set."""
    mcp = MCPServer(
        "task-api",
        instructions=(
            "Manage tasks in the task API. Call list_tasks to find a task's id "
            "before updating or deleting it."
        ),
    )

    async def request(method: str, path: str, **kwargs: Any) -> httpx2.Response:
        try:
            response = await http.request(method, path, **kwargs)
        except httpx2.RequestError as exc:
            raise ToolError(
                f"Task API not reachable at {http.base_url} ({exc.__class__.__name__}); "
                "start it with `uvicorn app.main:app`."
            ) from exc
        if response.is_error:
            try:
                detail = response.json().get("detail", response.text)
            except ValueError:
                detail = response.text
            raise ToolError(f"Task API returned {response.status_code}: {detail}")
        return response

    @mcp.tool(annotations=ToolAnnotations(readOnlyHint=True))
    async def list_tasks(
        done: Annotated[
            bool | None, Field(description="Only completed (true) or open (false) tasks; omit for all.")
        ] = None,
    ) -> list[dict[str, Any]]:
        """List all tasks, ordered by id. Use it to find a task's id."""
        params: dict[str, Any] = {"limit": PAGE_SIZE}
        if done is not None:
            params["done"] = done
        tasks: list[dict[str, Any]] = []
        while True:
            page = (await request("GET", "/tasks", params={**params, "skip": len(tasks)})).json()
            tasks.extend(page)
            if len(page) < PAGE_SIZE:
                return tasks

    @mcp.tool()
    async def create_task(
        title: Annotated[str, Field(min_length=1, max_length=200)],
        description: str | None = None,
        done: bool = False,
        priority: Priority = 0,
        due_date: Annotated[
            DueDate | None, Field(description="YYYY-MM-DD; omit for 7 days after creation.")
        ] = None,
    ) -> dict[str, Any]:
        """Create a task and return it, including its new id."""
        payload = {"title": title, "description": description, "done": done, "priority": priority}
        if due_date is not None:
            payload["due_date"] = due_date.isoformat()
        return (await request("POST", "/tasks", json=payload)).json()

    @mcp.tool(annotations=ToolAnnotations(idempotentHint=True))
    async def update_task(
        task_id: TaskId,
        title: Annotated[str | None, Field(min_length=1, max_length=200)] = None,
        description: str | None = None,
        done: bool | None = None,
        priority: Priority | None = None,
        due_date: DueDate | None = None,
        clear_description: Annotated[
            bool, Field(description="Set true to remove the description.")
        ] = False,
    ) -> dict[str, Any]:
        """Change only the given fields of a task and return the updated task."""
        if clear_description and description is not None:
            raise ToolError("Pass either description or clear_description, not both.")
        changes = {
            field: value
            for field, value in {
                "title": title,
                "description": description,
                "done": done,
                "priority": priority,
                "due_date": due_date and due_date.isoformat(),
            }.items()
            if value is not None
        }
        if clear_description:
            changes["description"] = None
        if not changes:
            raise ToolError("Nothing to update: pass at least one field to change.")
        return (await request("PATCH", f"/tasks/{task_id}", json=changes)).json()

    @mcp.tool(annotations=ToolAnnotations(destructiveHint=True, idempotentHint=True))
    async def delete_task(task_id: TaskId) -> str:
        """Delete a task permanently."""
        await request("DELETE", f"/tasks/{task_id}")
        return f"Deleted task {task_id}."

    return mcp


def main() -> None:
    import anyio

    async def serve() -> None:
        async with httpx2.AsyncClient(base_url=API_URL, timeout=10) as http:
            await create_server(http).run_stdio_async()

    anyio.run(serve)


if __name__ == "__main__":
    main()
