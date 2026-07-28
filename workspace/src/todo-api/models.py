from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class TodoCreate:
    """Input model for creating a todo (no id, no created_at)."""
    title: str
    done: bool = False


@dataclass
class Todo:
    """Full todo model returned to clients."""
    id: int
    title: str
    done: bool = False
    created_at: datetime = field(default_factory=datetime.now)
