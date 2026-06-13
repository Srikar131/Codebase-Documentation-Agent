"""JSON-file persistence for expenses."""

from __future__ import annotations

import json
from pathlib import Path

from .models import Expense

DEFAULT_DB = Path.home() / ".expense_tracker.json"


class Store:
    """Load and save expenses to a JSON file on disk."""

    def __init__(self, path: Path = DEFAULT_DB) -> None:
        self.path = Path(path)

    def load(self) -> list[Expense]:
        if not self.path.exists():
            return []
        raw = json.loads(self.path.read_text(encoding="utf-8"))
        return [Expense.from_dict(item) for item in raw]

    def save(self, expenses: list[Expense]) -> None:
        data = [e.to_dict() for e in expenses]
        self.path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    def add(self, expense: Expense) -> None:
        expenses = self.load()
        expenses.append(expense)
        self.save(expenses)

    def remove(self, expense_id: str) -> bool:
        expenses = self.load()
        kept = [e for e in expenses if e.id != expense_id]
        if len(kept) == len(expenses):
            return False
        self.save(kept)
        return True
