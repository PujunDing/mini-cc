import pytest
from fastapi.testclient import TestClient

import main

client: TestClient = TestClient(main.app)


@pytest.fixture(autouse=True)
def reset_store() -> None:
    """Reset in-memory store before each test."""
    main._todos.clear()
    main._next_id = 1


def test_get_todos_empty() -> None:
    """GET /todos returns an empty list initially."""
    resp = client.get("/todos")
    assert resp.status_code == 200
    assert resp.json() == []


def test_create_todo() -> None:
    """POST /todos creates a todo and returns it with 201."""
    payload: dict[str, str | bool] = {"title": "Buy milk", "done": False}
    resp = client.post("/todos", json=payload)
    assert resp.status_code == 201
    data: dict = resp.json()
    assert data["id"] == 1
    assert data["title"] == "Buy milk"
    assert data["done"] is False
    assert "created_at" in data


def test_delete_todo() -> None:
    """DELETE /todos/{id} removes a todo."""
    # first create one
    client.post("/todos", json={"title": "Delete me", "done": False})
    resp = client.delete("/todos/1")
    assert resp.status_code == 200
    assert resp.json() == {"detail": "Todo 1 deleted"}
    # verify it's gone
    assert client.get("/todos").json() == []


def test_delete_todo_not_found() -> None:
    """DELETE /todos/{id} returns 404 when id does not exist."""
    resp = client.delete("/todos/999")
    assert resp.status_code == 404
    assert resp.json()["detail"] == "Todo 999 not found"
