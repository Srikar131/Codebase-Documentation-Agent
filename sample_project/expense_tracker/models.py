"""Domain models for the expense tracker."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from uuid import uuid4

CATEGORIES = ("food", "transport", "rent", "utilities", "fun", "other")


@dataclass
class Expense:
    """A single recorded expense."""

    amount: float
    category: str
    note: str = ""
    spent_on: date = field(default_factory=date.today)
    id: str = field(default_factory=lambda: uuid4().hex[:8])

    def __post_init__(self) -> None:
        if self.amount <= 0:
            raise ValueError("amount must be positive")
        if self.category not in CATEGORIES:
            raise ValueError(f"unknown category: {self.category}")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "amount": self.amount,
            "category": self.category,
            "note": self.note,
            "spent_on": self.spent_on.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Expense":
        return cls(
            amount=data["amount"],
            category=data["category"],
            note=data.get("note", ""),
            spent_on=date.fromisoformat(data["spent_on"]),
            id=data["id"],
        )
