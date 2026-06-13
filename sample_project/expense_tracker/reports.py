"""Aggregations and simple reports over recorded expenses."""

from __future__ import annotations

from collections import defaultdict

from .models import Expense


def total(expenses: list[Expense]) -> float:
    """Sum of all expense amounts."""
    return round(sum(e.amount for e in expenses), 2)


def by_category(expenses: list[Expense]) -> dict[str, float]:
    """Map each category to its total spend, highest first."""
    totals: dict[str, float] = defaultdict(float)
    for e in expenses:
        totals[e.category] += e.amount
    return dict(sorted(totals.items(), key=lambda kv: kv[1], reverse=True))


def monthly(expenses: list[Expense]) -> dict[str, float]:
    """Map each YYYY-MM bucket to its total spend."""
    totals: dict[str, float] = defaultdict(float)
    for e in expenses:
        bucket = e.spent_on.strftime("%Y-%m")
        totals[bucket] += e.amount
    return dict(sorted(totals.items()))


def render_summary(expenses: list[Expense]) -> str:
    """Build a plain-text summary suitable for the terminal."""
    if not expenses:
        return "No expenses recorded yet."
    lines = [f"Total: {total(expenses):.2f}", "", "By category:"]
    for category, amount in by_category(expenses).items():
        lines.append(f"  {category:<12} {amount:>10.2f}")
    return "\n".join(lines)
