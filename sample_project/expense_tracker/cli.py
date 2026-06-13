"""Command-line interface for the expense tracker.

Usage:
    python -m expense_tracker.cli add 12.50 food --note "lunch"
    python -m expense_tracker.cli list
    python -m expense_tracker.cli report
    python -m expense_tracker.cli remove <id>
"""

from __future__ import annotations

import argparse
import sys

from .models import CATEGORIES, Expense
from .reports import render_summary
from .storage import Store


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="expense_tracker", description="Track expenses.")
    sub = parser.add_subparsers(dest="command", required=True)

    add = sub.add_parser("add", help="record an expense")
    add.add_argument("amount", type=float)
    add.add_argument("category", choices=CATEGORIES)
    add.add_argument("--note", default="")

    sub.add_parser("list", help="list all expenses")
    sub.add_parser("report", help="print a spending summary")

    rm = sub.add_parser("remove", help="remove an expense by id")
    rm.add_argument("id")

    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    store = Store()

    if args.command == "add":
        expense = Expense(amount=args.amount, category=args.category, note=args.note)
        store.add(expense)
        print(f"Added {expense.amount:.2f} to {expense.category} (id {expense.id})")

    elif args.command == "list":
        expenses = store.load()
        if not expenses:
            print("No expenses recorded.")
        for e in expenses:
            print(f"{e.id}  {e.spent_on}  {e.category:<10} {e.amount:>8.2f}  {e.note}")

    elif args.command == "report":
        print(render_summary(store.load()))

    elif args.command == "remove":
        ok = store.remove(args.id)
        print("Removed." if ok else f"No expense with id {args.id}.")

    return 0


if __name__ == "__main__":
    sys.exit(main())
