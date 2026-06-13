"""Tests for the reports aggregation helpers."""

from datetime import date

from expense_tracker.models import Expense
from expense_tracker.reports import by_category, monthly, total


def _sample() -> list[Expense]:
    return [
        Expense(10.0, "food", spent_on=date(2024, 1, 5)),
        Expense(5.5, "food", spent_on=date(2024, 1, 9)),
        Expense(40.0, "rent", spent_on=date(2024, 2, 1)),
    ]


def test_total_sums_amounts():
    assert total(_sample()) == 55.5


def test_by_category_is_sorted_desc():
    result = by_category(_sample())
    assert list(result) == ["rent", "food"]
    assert result["food"] == 15.5


def test_monthly_buckets():
    result = monthly(_sample())
    assert result == {"2024-01": 15.5, "2024-02": 40.0}
