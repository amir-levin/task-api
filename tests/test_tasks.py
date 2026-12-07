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


def test_update_task_rejects_null_title(client):
    task = create(client)
    response = client.patch(f"/tasks/{task['id']}", json={"title": None})
    assert response.status_code == 422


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
