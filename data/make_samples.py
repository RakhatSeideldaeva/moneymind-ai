"""Generate synthetic sample statements in 3 formats (no real personal data).

Run: python data/make_samples.py
"""

import random
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

OUT = Path(__file__).parent
random.seed(42)

MERCHANTS = [
    ("Magnum Cash&Carry", 2500, 9000), ("Small супермаркет", 800, 4000), ("Galmart", 3000, 12000),
    ("Coffee Boom", 900, 2200), ("KFC Абая", 1800, 4000), ("Glovo доставка", 2500, 6000),
    ("Yandex Go", 700, 2500), ("Onay пополнение", 1000, 3000), ("Аптека Europharma", 600, 5000),
    ("Wildberries", 2000, 15000), ("Kinopark 8", 2500, 4500), ("Печать конспектов", 300, 1500),
    ("Перевод другу", 2000, 10000),
]
MONTHLY = [(3, "Spotify", 1490), (5, "Beeline мобильная связь", 2990)]  # (day of month, name, amount)


def generate(start: date, days: int, per_day=(1, 4)):
    rows = []
    for d in range(days):
        day = start + timedelta(days=d)
        for _ in range(random.randint(*per_day)):
            name, lo, hi = random.choice(MERCHANTS)
            amount = lo if lo == hi else round(random.randint(lo, hi), -1)
            rows.append((day, name, amount))
        for dom, name, amount in MONTHLY:
            if day.day == dom:
                rows.append((day, name, amount))
    return rows


def main():
    # Format 1: simple English expense list (positive amounts), used for the evaluation questions
    rows = generate(date(2026, 11, 1), 20)
    pd.DataFrame(rows, columns=["date", "description", "amount"]).assign(
        date=lambda d: pd.to_datetime(d["date"]).dt.strftime("%Y-%m-%d")
    ).to_csv(OUT / "november_2026.csv", index=False)

    # Format 2: bank-statement style, Russian headers, ';' separator, signed amounts with ₸, incomes included
    rows = generate(date(2026, 10, 1), 31)
    lines = ["Дата;Сумма;Операция;Детали"]
    for day, name, amount in rows:
        money = f"{amount:,.2f}".replace(",", " ").replace(".", ",")
        lines.append(f"{day:%d.%m.%y};- {money} ₸;Покупка;{name}")
    lines.append("05.10.26;+ 60 000,00 ₸;Пополнение;Стипендия")
    lines.append("20.10.26;+ 25 000,00 ₸;Перевод;От мамы")
    (OUT / "statement_ru.csv").write_text("\n".join(lines), encoding="utf-8")

    # Format 3: Excel with Kazakh headers
    rows = generate(date(2026, 9, 1), 30)
    pd.DataFrame(rows, columns=["Күні", "Сипаттама", "Сома"]).to_excel(OUT / "expenses_kz.xlsx", index=False)
    print("written:", *sorted(p.name for p in OUT.glob("*.*") if p.suffix in {".csv", ".xlsx"}))


if __name__ == "__main__":
    main()
