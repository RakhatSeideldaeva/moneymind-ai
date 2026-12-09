# AGENTS.md — instructions for the coding agent

## Project
MoneyMind AI: a Streamlit app that loads a student's expenses (CSV/XLSX), categorizes them with an LLM,
forecasts month-end spending and answers questions through a tool-calling agent. Read PLAN.md first.

## Stack and layout
- Python 3.11, Streamlit, pandas, openpyxl, openai (client pointed at https://openrouter.ai/api/v1), pytest.
- Code in `moneymind/`, UI in `app.py`, tests in `tests/`, evaluation in `eval/`, sample data in `data/`.

## Rules
- Never write API keys into code or files. Read `OPENROUTER_API_KEY` from the environment (python-dotenv is fine; `.env` stays ignored).
- All arithmetic happens in `moneymind/tools.py` as pure, typed functions with docstrings. The LLM never computes numbers itself.
- Amounts are in tenge (KZT), stored as float; dates as pandas datetime.
- Categories are a fixed list (moneymind/__init__.py): food, cafe, transport, shopping, subscriptions, education, health, entertainment, other.
- LLM output must be JSON and validated; on invalid output fall back to keyword rules, don't crash.
- Every new function in `tools.py` and `loader.py` gets a pytest test. Run `pytest` before saying a task is done.
- Keep changes small: one task per session, show the diff, don't touch files outside the task.
- Don't add dependencies without saying why; add them to `requirements.txt`.
- If you are unsure about a requirement, ask instead of guessing.
