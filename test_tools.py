import pandas as pd
import pytest

from moneymind import tools


@pytest.fixture
def df():
    return pd.DataFrame({
        "date": pd.to_datetime(["2026-11-01", "2026-11-01", "2026-11-05", "2026-11-10"]),
        "description": ["Magnum", "Coffee Boom", "Wildberries", "Yandex Go"],
        "amount": [10000.0, 2000.0, 15000.0, 3000.0],
        "category": ["food", "cafe", "shopping", "transport"],
    })


def test_total_and_categories(df):
    assert tools.total_spent(df) == 30000
    by_cat = tools.spending_by_category(df)
    assert list(by_cat)[0] == "shopping"
    assert by_cat["food"] == 10000
    assert tools.category_total(df, "cafe") == 2000
    assert tools.category_total(df, "health") == 0


def test_period_and_daily_average(df):
    assert tools.period(df) == {"first": "2026-11-01", "last": "2026-11-10", "days": 10}
    assert tools.daily_average(df) == 3000


def test_forecast(df):
    f = tools.forecast_month_end(df)
    assert f["days_passed"] == 10
    assert f["days_left"] == 20
    assert f["forecast_total"] == 90000


def test_balance_questions():
    assert tools.balance_after(50000, 3000, 10) == 20000
    assert tools.days_money_lasts(80000, 4500) == 17
    assert tools.max_daily_spend(60000, 10) == 6000
    with pytest.raises(ValueError):
        tools.days_money_lasts(1000, 0)


def test_top_expenses(df):
    top = tools.top_expenses(df, 2)
    assert [t["amount"] for t in top] == [15000, 10000]
    assert tools.top_expenses(df, 1, category="cafe")[0]["description"] == "Coffee Boom"


def test_savings_plan_only_cuts_non_essential(df):
    plan = tools.savings_plan(df, 5000)
    assert set(plan["cuts"]) <= {"cafe", "shopping", "subscriptions", "entertainment"}
    assert plan["reachable"]
    assert plan["achieved"] == pytest.approx(5000, abs=0.05)


def test_savings_plan_unreachable(df):
    plan = tools.savings_plan(df, 10**6)
    assert not plan["reachable"]


def test_forecast_mid_month():
    d = pd.DataFrame({
        "date": pd.to_datetime(["2026-11-20", "2026-11-25"]),
        "description": ["a", "b"],
        "amount": [5000.0, 5000.0],
        "category": ["food", "food"],
    })
    fc = tools.forecast_month_end(d)
    assert fc["days_observed"] == 6
    assert fc["days_left"] == 5
    assert fc["forecast_total"] == pytest.approx(18333.33, abs=0.01)
