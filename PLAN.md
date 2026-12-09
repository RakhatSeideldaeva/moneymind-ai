# PLAN — MoneyMind AI

Group 10: Rakhat Seideldaeva, Altynai Kurmankul, Aizere Orynbassarova
Written before the code, on [date of commit].

## Problem and user
Students often don't know where their money goes and run out before the end of the month.
User: a student who uploads their expenses and wants to understand and control them.

## Product (MVP)
1. Upload expenses as CSV or Excel (columns: date, description, amount).
2. Each transaction is categorized (food, transport, cafe, shopping, subscriptions, education, health, other).
3. Dashboard: spending by category (chart) and the total.
4. End-of-month forecast based on the average daily spending so far.
5. Chat: the user asks questions ("If I spend 3,000 tenge per day, how much will I have left?").
   The agent answers by calling Python tools, so the numbers come from code, not from the model.

Stretch: savings plan / find unnecessary spending; answers in Russian and Kazakh.

## Architecture
- Python 3.11, Streamlit (UI), pandas (data), OpenAI SDK pointed at OpenRouter (LLM).
- `moneymind/loader.py` — read CSV/XLSX, normalize columns.
- `moneymind/categorize.py` — LLM categorization in batches (JSON output) + keyword rules as fallback.
- `moneymind/tools.py` — pure functions: total_by_category, daily_average, forecast_month_end,
  balance_after(daily_spend, days, budget), top_expenses.
- `moneymind/agent.py` — tool-calling loop: the model picks a tool, we run it, return the result, max 5 steps.
- `app.py` — Streamlit pages: upload, dashboard, chat.
- API key only in the environment variable `OPENROUTER_API_KEY` (`.env` is in `.gitignore`).

## Evaluation
1. Categorization: `eval/transactions_labeled.csv` — 100 transactions labelled by hand.
   Metric: accuracy (and per-category errors). Baseline: keyword rules only.
2. Questions: `eval/questions.json` — 20 questions with exact answers computed by hand.
   Compare: our agent (with tools) vs the same model without tools. Metric: % correct (±1 tenge).
3. `python -m eval.run_eval` prints both results; results are copied into README.

## Tests
`pytest` for loader and tools (known inputs → known outputs), agent tested with a mocked model.

## Who does what
- Rakhat: agent.py, tools.py, categorize.py
- Altynai: app.py (upload, charts, chat), loader.py
- Aizere: test data, labelled set, questions, eval/run_eval.py, tests

## Schedule
- Day 1: PLAN, AGENTS, loader + tools + tests, sample data.
- Day 2: categorization, agent loop, Streamlit UI end to end.
- Day 3: evaluation, README, DECISIONS, REFLECTION, tag v1.0, backup video.

## Risks
- Free OpenRouter limit (50 requests/day): categorize in batches of 25, cache results to disk,
  use the strongest free model for planning and a cheaper one for routine edits.
