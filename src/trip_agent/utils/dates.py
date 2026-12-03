from collections.abc import Iterator
from datetime import date, timedelta


def each_night(check_in: date, check_out: date) -> Iterator[date]:
    """Yield every night of a stay (check-in day up to, not including, check-out)."""
    d = check_in
    while d < check_out:
        yield d
        d += timedelta(days=1)


def next_month_start(month: int, today: date) -> date:
    """First day of the next occurrence of `month` that is still ahead of today."""
    year = today.year if month > today.month else today.year + 1
    return date(year, month, 1)


def first_weekday_on_or_after(d: date, weekday: int) -> date:
    """weekday: Monday=0 ... Sunday=6."""
    return d + timedelta(days=(weekday - d.weekday()) % 7)


def next_future_date(d: date, today: date) -> date:
    """Move a date forward by whole years until it is after today (for dates given without a year)."""
    while d <= today:
        d = d.replace(year=d.year + 1)
    return d


def day_of_year_fraction(d: date) -> float:
    """Position in the year as a month-like float in [1, 13): Jan 1 -> 1.0, mid-July -> ~7.5."""
    return 1 + (d.timetuple().tm_yday - 1) / 365 * 12
