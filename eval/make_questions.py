"""Build eval/questions.json: 20 questions about eval/november_2026_categorized.csv.

Expected answers are computed here with plain pandas, independently of moneymind/tools.py,
so a bug in tools.py shows up as a wrong agent answer. Check a few of them by hand as well.
Run: python eval/make_questions.py
"""

import json
from pathlib import Path

import pandas as pd

HERE = Path(__file__).parent
df = pd.read_csv(HERE / "november_2026_categorized.csv", parse_dates=["date"])

total = df.amount.sum()
cat = df.groupby("category").amount.sum()
days = (df.date.max() - df.date.min()).days + 1          # 1..20 Nov = 20
per_day = total / days
days_in_nov = 30
last_day = df.date.max().day                             # 20
left = days_in_nov - last_day                            # 10
forecast = total / last_day * days_in_nov                # data starts on 1 Nov

Q = [
    ("How much did I spend in total?", total),
    ("How much did I spend on food (groceries)?", cat["food"]),
    ("How much did I spend in cafes and on food delivery?", cat["cafe"]),
    ("How much did I spend on transport?", cat["transport"]),
    ("Which category do I spend the most on?", cat.idxmax()),
    ("What is my average spending per day?", per_day),
    ("If I keep spending like this, how much will I spend in total this month?", forecast),
    ("How many days are left in the month?", left),
    ("I have 50,000 tenge. If I spend 3,000 tenge per day until the end of the month, how much will I have left?",
     50000 - 3000 * left),
    ("I have 80,000 tenge. For how many full days is it enough if I spend 4,500 tenge a day?", 80000 // 4500),
    ("I have 60,000 tenge. How much can I spend per day so that it lasts until the end of the month?", 60000 / left),
    ("What was my single biggest expense (amount)?", df.amount.max()),
    ("What was my biggest expense in the cafe category (amount)?", df[df.category == "cafe"].amount.max()),
    ("How much do I pay for subscriptions and mobile?", cat["subscriptions"]),
    ("How much did I spend on entertainment?", cat["entertainment"]),
    ("How much did I spend on shopping and cafes together?", cat["shopping"] + cat["cafe"]),
    ("I have 100,000 tenge. If I spend my current average per day, how much will I have after 10 days?",
     100000 - per_day * 10),
    ("How much did I spend on health?", cat["health"]),
    ("Сколько я потратил на такси и транспорт?", cat["transport"]),
    ("Азық-түлікке қанша ақша жұмсадым?", cat["food"]),
]

out = []
for i, (q, a) in enumerate(Q, 1):
    is_num = not isinstance(a, str)
    out.append({"id": i, "question": q, "type": "number" if is_num else "category",
                "expected": round(float(a), 2) if is_num else a})
(HERE / "questions.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
for item in out:
    print(item["id"], item["expected"], "|", item["question"])
