"""Pure calculation functions. The agent calls these; the LLM never does arithmetic itself.

All functions take a DataFrame with columns date, description, amount, category
(as produced by loader + categorize) and return plain Python values.
"""

from __future__ import annotations

import calendar

import pandas as pd

ESSENTIAL = {"food", "transport", "health", "education"}


def _r(x: float) -> float:
    return round(float(x), 2)


def total_spent(df: pd.DataFrame) -> float:
    """Total money spent in the data."""
    return _r(df["amount"].sum())


def spending_by_category(df: pd.DataFrame) -> dict[str, float]:
    """Money spent per category, largest first."""
    s = df.groupby("category")["amount"].sum().sort_values(ascending=False)
    return {k: _r(v) for k, v in s.items()}


def category_total(df: pd.DataFrame, category: str) -> float:
    """Money spent in one category (0 if none)."""
    return _r(df.loc[df["category"] == category, "amount"].sum())


def period(df: pd.DataFrame) -> dict:
    """First date, last date and number of calendar days covered (inclusive)."""
    first, last = df["date"].min(), df["date"].max()
    return {"first": first.date().isoformat(), "last": last.date().isoformat(), "days": int((last - first).days) + 1}


def daily_average(df: pd.DataFrame) -> float:
    """Average spending per calendar day over the covered period."""
    return _r(df["amount"].sum() / period(df)["days"])


def forecast_month_end(df: pd.DataFrame) -> dict:
    """Forecast total spending for the month of the last transaction.

    Uses spending so far in that month divided by days passed (from day 1 to the last date),
    multiplied by the number of days in the month.
    """
    last = df["date"].max()
    month = df[(df["date"].dt.year == last.year) & (df["date"].dt.month == last.month)]
    spent = month["amount"].sum()
    days_passed = last.day
    days_in_month = calendar.monthrange(last.year, last.month)[1]
    per_day = spent / days_passed
    return {
        "month": f"{last.year}-{last.month:02d}",
        "spent_so_far": _r(spent),
        "days_passed": days_passed,
        "days_left": days_in_month - days_passed,
        "daily_rate": _r(per_day),
        "forecast_total": _r(per_day * days_in_month),
    }


def balance_after(balance: float, daily_spend: float, days: int) -> float:
    """Money left after spending daily_spend every day for `days` days."""
    return _r(balance - daily_spend * days)


def days_left_in_month(df: pd.DataFrame) -> int:
    """Days remaining in the month after the last transaction date."""
    return forecast_month_end(df)["days_left"]


def days_money_lasts(balance: float, daily_spend: float) -> int:
    """How many full days the balance lasts at daily_spend per day."""
    if daily_spend <= 0:
        raise ValueError("daily_spend must be positive")
    return int(balance // daily_spend)


def max_daily_spend(balance: float, days: int) -> float:
    """Largest equal amount per day so that balance lasts `days` days."""
    if days <= 0:
        raise ValueError("days must be positive")
    return _r(balance / days)


def top_expenses(df: pd.DataFrame, n: int = 5, category: str | None = None) -> list[dict]:
    """The n largest single expenses, optionally inside one category."""
    d = df if category is None else df[df["category"] == category]
    rows = d.nlargest(n, "amount")
    return [
        {"date": r.date.date().isoformat(), "description": r.description, "amount": _r(r.amount), "category": r.category}
        for r in rows.itertuples()
    ]


def savings_plan(df: pd.DataFrame, target_saving: float) -> dict:
    """Suggest cuts in non-essential categories to save target_saving per month.

    The cut is split between non-essential categories in proportion to how much is spent there,
    and is capped at 50% of each category. Amounts are scaled to a 30-day month.
    """
    days = period(df)["days"]
    monthly = {c: v * 30 / days for c, v in spending_by_category(df).items()}
    flexible = {c: v for c, v in monthly.items() if c not in ESSENTIAL and c != "other"}
    pool = sum(flexible.values())
    cuts = {}
    if pool > 0:
        for c, v in flexible.items():
            cuts[c] = _r(min(target_saving * v / pool, v * 0.5))
    achieved = _r(sum(cuts.values()))
    return {"monthly_spending": {c: _r(v) for c, v in monthly.items()}, "cuts": cuts,
            "achieved": achieved, "target": _r(target_saving), "reachable": achieved >= target_saving - 0.01}
