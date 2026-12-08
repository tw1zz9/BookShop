"""Data shared by the dashboard, its detail window and its exports."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal


@dataclass(frozen=True)
class ChartData:
    start: date
    end: date
    months: tuple
    totals: tuple
    quantities: tuple
    titles: tuple

    @property
    def order_count(self):
        return sum(self.quantities)


def make_chart(start, end, monthly, titles):
    lookup = {(month.year, month.month): (total, count) for month, total, count in monthly}
    months = sorted(lookup)
    if months and (months[-1][0] - months[0][0]) * 12 + months[-1][1] - months[0][1] < 60:
        # Preserve zero-sales months between the first and last active months.
        last = months[-1]
        year, month = months[0]
        months = []
        while (year, month) <= last:
            months.append((year, month))
            year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    values = [lookup.get(month, (Decimal(0), 0)) for month in months]
    return ChartData(
        start, end, tuple(f"{month:02}.{year % 100:02}" for year, month in months),
        tuple(total for total, _ in values), tuple(count for _, count in values), tuple(titles),
    )
