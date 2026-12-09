"""Tool-calling agent: the model decides which calculation to run, Python runs it."""

from __future__ import annotations

import json
from dataclasses import dataclass, field

import pandas as pd

from . import CATEGORIES, tools
from .llm import get_client, get_model

MAX_STEPS = 5

SYSTEM = """You are MoneyMind, a personal finance assistant for a student in Kazakhstan.
The user's expenses are already loaded. Amounts are in tenge (₸).
Rules:
- NEVER calculate numbers yourself. For every number in your answer call a tool and use its result.
- If the question needs several steps, call several tools (e.g. days_left_in_month, then balance_after).
- If the user does not give a needed value (e.g. their balance), ask for it.
- Answer in the user's language (Russian, Kazakh or English), briefly.
- End every answer with a line `ANSWER: <the main number or category>`."""

_CAT = {"type": "string", "enum": CATEGORIES}


def _fn(name: str, description: str, props: dict | None = None, required: list[str] | None = None) -> dict:
    return {"type": "function", "function": {
        "name": name, "description": description,
        "parameters": {"type": "object", "properties": props or {}, "required": required or []}}}


TOOL_SPECS = [
    _fn("total_spent", "Total money spent in the loaded data."),
    _fn("spending_by_category", "Money spent per category, largest first."),
    _fn("category_total", "Money spent in one category.", {"category": _CAT}, ["category"]),
    _fn("period", "First date, last date and number of days covered by the data."),
    _fn("daily_average", "Average spending per day over the period."),
    _fn("forecast_month_end", "Forecast of total spending for the current month, days passed and days left."),
    _fn("days_left_in_month", "Days remaining in the month after the last transaction."),
    _fn("balance_after", "Money left after spending daily_spend per day for `days` days.",
        {"balance": {"type": "number"}, "daily_spend": {"type": "number"}, "days": {"type": "integer"}},
        ["balance", "daily_spend", "days"]),
    _fn("days_money_lasts", "How many full days a balance lasts at daily_spend per day.",
        {"balance": {"type": "number"}, "daily_spend": {"type": "number"}}, ["balance", "daily_spend"]),
    _fn("max_daily_spend", "Largest equal daily amount so the balance lasts `days` days.",
        {"balance": {"type": "number"}, "days": {"type": "integer"}}, ["balance", "days"]),
    _fn("top_expenses", "The n largest single expenses, optionally in one category.",
        {"n": {"type": "integer"}, "category": _CAT}, []),
    _fn("savings_plan", "Suggest cuts in non-essential categories to save target_saving per month.",
        {"target_saving": {"type": "number"}}, ["target_saving"]),
]

# tools that need the expenses table as first argument
_NEEDS_DF = {"total_spent", "spending_by_category", "category_total", "period", "daily_average",
             "forecast_month_end", "days_left_in_month", "top_expenses", "savings_plan"}


def run_tool(df: pd.DataFrame, name: str, args: dict):
    """Execute one tool by name. Errors are returned as {'error': ...} so the model can recover."""
    fn = getattr(tools, name, None)
    if fn is None or name not in {t["function"]["name"] for t in TOOL_SPECS}:
        return {"error": f"unknown tool {name}"}
    try:
        return fn(df, **args) if name in _NEEDS_DF else fn(**args)
    except Exception as exc:
        return {"error": str(exc)}


@dataclass
class AgentResult:
    answer: str
    tool_calls: list[dict] = field(default_factory=list)
    steps: int = 0


class MoneyAgent:
    def __init__(self, df: pd.DataFrame, client=None, model: str | None = None):
        self.df = df
        self.client = client
        self.model = model or get_model()
        self.history: list[dict] = []  # user/assistant turns kept for the chat

    def ask(self, question: str) -> AgentResult:
        client = self.client or get_client()
        messages = [{"role": "system", "content": SYSTEM}, *self.history, {"role": "user", "content": question}]
        calls: list[dict] = []
        for step in range(1, MAX_STEPS + 1):
            resp = client.chat.completions.create(model=self.model, messages=messages, tools=TOOL_SPECS, temperature=0)
            msg = resp.choices[0].message
            if not msg.tool_calls:
                answer = msg.content or ""
                self.history += [{"role": "user", "content": question}, {"role": "assistant", "content": answer}]
                return AgentResult(answer, calls, step)
            messages.append({"role": "assistant", "content": msg.content or "", "tool_calls": [
                {"id": tc.id, "type": "function", "function": {"name": tc.function.name, "arguments": tc.function.arguments}}
                for tc in msg.tool_calls]})
            for tc in msg.tool_calls:
                try:
                    args = json.loads(tc.function.arguments or "{}")
                except json.JSONDecodeError:
                    args = {}
                result = run_tool(self.df, tc.function.name, args)
                calls.append({"tool": tc.function.name, "args": args, "result": result})
                messages.append({"role": "tool", "tool_call_id": tc.id, "content": json.dumps(result, ensure_ascii=False)})
        return AgentResult("Sorry, I could not finish the calculation in time. Please rephrase the question.", calls, MAX_STEPS)


BASELINE_SYSTEM = """You are a personal finance assistant for a student in Kazakhstan. Amounts are in tenge.
Below are all the user's expenses as CSV. Answer the question briefly.
End every answer with a line `ANSWER: <the main number or category>`."""


def baseline_answer(df: pd.DataFrame, question: str, client=None, model: str | None = None) -> str:
    """The same model without tools: it gets the raw table and must compute by itself."""
    client = client or get_client()
    table = df[["date", "description", "amount", "category"]].assign(date=df["date"].dt.date).to_csv(index=False)
    resp = client.chat.completions.create(
        model=model or get_model(), temperature=0,
        messages=[{"role": "system", "content": BASELINE_SYSTEM + "\n\n" + table}, {"role": "user", "content": question}])
    return resp.choices[0].message.content or ""
