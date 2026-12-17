import calendar
import pandas as pd

ESSENTIAL = {"food", "transport", "health", "education"}


def _r(x):
    return round(float(x), 2)


def total_spent(df):
    return _r(df["amount"].sum())


def spending_by_category(df):
    s = df.groupby("category")["amount"].sum().sort_values(ascending=False)
    return {k: _r(v) for k, v in s.items()}


def category_total(df, category):
    return _r(df.loc[df["category"] == category, "amount"].sum())


def period(df):
    first, last = df["date"].min(), df["date"].max()
    return {
        "first": first.date().isoformat(),
        "last": last.date().isoformat(),
        "days": int((last - first).days) + 1,
    }


def daily_average(df):
    return _r(df["amount"].sum() / period(df)["days"])


def forecast_month_end(df):
    """Прогноз трат до конца месяца по среднему расходу за наблюдаемые дни."""
    last = df["date"].max()
    month = df[(df["date"].dt.year == last.year) & (df["date"].dt.month == last.month)]
    spent = month["amount"].sum()
    first = month["date"].min()
    days_observed = (last - first).days + 1
    days_in_month = calendar.monthrange(last.year, last.month)[1]
    days_left = days_in_month - last.day
    per_day = spent / days_observed

    return {
        "month": f"{last.year}-{last.month:02d}",
        "spent_so_far": _r(spent),
        "days_passed": last.day,
        "days_observed": days_observed,
        "days_left": days_left,
        "daily_rate": _r(per_day),
        "forecast_total": _r(spent + per_day * days_left),
    }


def balance_after(balance, daily_spend, days):
    return _r(balance - daily_spend * days)


def days_left_in_month(df):
    return forecast_month_end(df)["days_left"]


def days_money_lasts(balance, daily_spend):
    if daily_spend <= 0:
        raise ValueError("daily_spend must be positive")
    return int(balance // daily_spend)


def max_daily_spend(balance, days):
    if days <= 0:
        raise ValueError("days must be positive")
    return _r(balance / days)


def top_expenses(df, n=5, category=None):
    d = df if category is None else df[df["category"] == category]
    rows = d.nlargest(n, "amount")
    return [
        {
            "date": r.date.date().isoformat(),
            "description": r.description,
            "amount": _r(r.amount),
            "category": r.category,
        }
        for r in rows.itertuples()
    ]


def savings_plan(df, target_saving):
    """План экономии на месяц: режем необязательные категории пропорционально (макс. 50%)."""
    days = period(df)["days"]
    monthly = {c: v * 30 / days for c, v in spending_by_category(df).items()}
    flexible = {c: v for c, v in monthly.items() if c not in ESSENTIAL and c != "other"}
    pool = sum(flexible.values())

    cuts = {}
    if pool > 0:
        for c, v in flexible.items():
            cuts[c] = _r(min(target_saving * v / pool, v * 0.5))

    achieved = _r(sum(cuts.values()))
    return {
        "monthly_spending": {c: _r(v) for c, v in monthly.items()},
        "cuts": cuts,
        "achieved": achieved,
        "target": _r(target_saving),
        "reachable": achieved >= target_saving - 0.01,
    }
