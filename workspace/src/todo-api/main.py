from fastapi import FastAPI, HTTPException

from models import Todo, TodoCreate

app: FastAPI = FastAPI(title="Todo API")

_todos: list[Todo] = []
_next_id: int = 1


@app.get("/todos")
async def get_todos() -> list[Todo]:
    """Return all todos."""
    return _todos


@app.post("/todos", status_code=201)
async def create_todo(todo_in: TodoCreate) -> Todo:
    """Create a new todo."""
    global _next_id
    todo: Todo = Todo(
        id=_next_id,
        title=todo_in.title,
        done=todo_in.done,
    )
    _next_id += 1
    _todos.append(todo)
    return todo


@app.delete("/todos/{todo_id}")
async def delete_todo(todo_id: int) -> dict[str, str]:
    """Delete a todo by id."""
    for i, t in enumerate(_todos):
        if t.id == todo_id:
            _todos.pop(i)
            return {"detail": f"Todo {todo_id} deleted"}
    raise HTTPException(status_code=404, detail=f"Todo {todo_id} not found")
