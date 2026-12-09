"""Evaluate the AI features.

1. Categorization: LLM vs keyword-rules baseline on 100 hand-labelled transactions.
2. Questions: tool-calling agent vs the same model without tools on 20 questions with known answers.

Results are saved after every question in eval/results/, so if the free daily limit runs out
you can run the script again tomorrow (or with a teammate's key) and it continues.

Run:  python -m eval.run_eval            (both parts)
      python -m eval.run_eval --part cat (only categorization, ~4 requests)
      python -m eval.run_eval --part qa  (only questions, ~60 requests)
"""

from __future__ import annotations

import argparse
import json
import re
import time
from pathlib import Path

import pandas as pd

from moneymind.agent import MoneyAgent, baseline_answer
from moneymind.categorize import keyword_category, llm_categorize
from moneymind.llm import get_client, get_model

HERE = Path(__file__).parent
RESULTS = HERE / "results"
TOLERANCE = 1.0  # tenge


class Throttled:
    """Wraps the OpenAI client and waits between requests (free tier: 20 requests/minute)."""

    def __init__(self, client, delay: float = 3.5):
        self._client, self._delay, self._last = client, delay, 0.0
        self.calls = 0
        self.chat = self
        self.completions = self

    def create(self, **kwargs):
        wait = self._delay - (time.time() - self._last)
        if wait > 0:
            time.sleep(wait)
        self._last = time.time()
        self.calls += 1
        return self._client.chat.completions.create(**kwargs)


def extract_answer(text: str, kind: str = "number"):
    """Take the value after 'ANSWER:' (or the last line). Numbers -> float, categories -> lowercase text."""
    text = (text or "").strip()
    m = re.search(r"ANSWER:\s*(.+)", text, re.IGNORECASE)
    raw = m.group(1).strip() if m else (text.splitlines()[-1] if text else "")
    if kind != "number":
        return raw.strip(" .`*").lower()
    num = re.search(r"-?\s?\d[\d\s\u00a0,]*(?:[.,]\d+)?", raw)
    if not num:
        return raw.lower()
    s = re.sub(r"[\s\u00a0]", "", num.group(0))
    if re.search(r",\d{1,2}$", s) and "." not in s:
        s = s.replace(",", ".")  # 6000,5 -> 6000.5
    else:
        s = s.replace(",", "")   # 208,250 -> 208250
    try:
        return float(s)
    except ValueError:
        return raw.lower()


def is_correct(expected, got, kind: str) -> bool:
    if kind == "number":
        return isinstance(got, float) and abs(got - float(expected)) <= TOLERANCE
    return isinstance(got, str) and str(expected).lower() in got


def eval_categorization(client) -> dict:
    data = pd.read_csv(HERE / "transactions_labeled.csv")
    rules = data["description"].map(keyword_category)
    llm = llm_categorize(data["description"].tolist(), client=client, use_cache=False)
    data["rules"], data["llm"] = rules, llm
    data.to_csv(RESULTS / "categorization_predictions.csv", index=False)
    res = {
        "n": len(data),
        "rules_accuracy": round((data.rules == data.label).mean(), 3),
        "llm_accuracy": round((data.llm == data.label).mean(), 3),
        "llm_errors": data[data.llm != data.label][["description", "label", "llm"]].to_dict("records"),
    }
    (RESULTS / "categorization.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    return res


def eval_questions(client) -> list[dict]:
    df = pd.read_csv(HERE / "november_2026_categorized.csv", parse_dates=["date"])
    questions = json.loads((HERE / "questions.json").read_text(encoding="utf-8"))
    path = RESULTS / "questions.json"
    done = {r["id"]: r for r in json.loads(path.read_text(encoding="utf-8"))} if path.exists() else {}
    for q in questions:
        if q["id"] in done:
            continue
        try:
            agent = MoneyAgent(df, client=client).ask(q["question"])
            base = baseline_answer(df, q["question"], client=client)
        except Exception as exc:  # usually the rate limit
            print(f"stopped at question {q['id']}: {exc}\nRun again later; finished answers are saved.")
            break
        a, b = extract_answer(agent.answer, q["type"]), extract_answer(base, q["type"])
        done[q["id"]] = {**q, "agent_raw": agent.answer, "agent": a, "agent_ok": is_correct(q["expected"], a, q["type"]),
                         "agent_tools": [c["tool"] for c in agent.tool_calls], "baseline_raw": base,
                         "baseline": b, "baseline_ok": is_correct(q["expected"], b, q["type"])}
        print(f"Q{q['id']:>2} expected={q['expected']} agent={a} ({'ok' if done[q['id']]['agent_ok'] else 'X'}) "
              f"baseline={b} ({'ok' if done[q['id']]['baseline_ok'] else 'X'})")
        path.write_text(json.dumps(list(done.values()), ensure_ascii=False, indent=2), encoding="utf-8")
    return list(done.values())


def write_report(cat: dict | None, qa: list[dict]) -> str:
    lines = [f"# Evaluation results\n\nModel: `{get_model()}`\n"]
    if cat is None and (RESULTS / "categorization.json").exists():
        cat = json.loads((RESULTS / "categorization.json").read_text(encoding="utf-8"))
    if cat:
        lines += ["## Categorization (100 hand-labelled transactions)\n", "| Method | Accuracy |", "|---|---|",
                  f"| Keyword rules (baseline) | {cat['rules_accuracy']:.0%} |", f"| LLM | {cat['llm_accuracy']:.0%} |", ""]
    if qa:
        n = len(qa)
        a = sum(r["agent_ok"] for r in qa)
        b = sum(r["baseline_ok"] for r in qa)
        lines += [f"## Questions ({n} of 20 answered)\n", "| Method | Correct |", "|---|---|",
                  f"| Agent with tools | {a}/{n} ({a / n:.0%}) |", f"| Same model, no tools | {b}/{n} ({b / n:.0%}) |", "",
                  "| # | Expected | Agent | Baseline |", "|---|---|---|---|"]
        for r in sorted(qa, key=lambda r: r["id"]):
            lines.append(f"| {r['id']} | {r['expected']} | {r['agent']} {'✅' if r['agent_ok'] else '❌'} | "
                         f"{r['baseline']} {'✅' if r['baseline_ok'] else '❌'} |")
    report = "\n".join(lines) + "\n"
    (RESULTS / "report.md").write_text(report, encoding="utf-8")
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--part", choices=["cat", "qa", "all"], default="all")
    args = parser.parse_args()
    RESULTS.mkdir(exist_ok=True)
    client = Throttled(get_client())
    cat = eval_categorization(client) if args.part in ("cat", "all") else None
    qa = eval_questions(client) if args.part in ("qa", "all") else []
    if not qa and (RESULTS / "questions.json").exists():
        qa = json.loads((RESULTS / "questions.json").read_text(encoding="utf-8"))
    print(write_report(cat, qa))
    print(f"requests made: {client.calls}")


if __name__ == "__main__":
    main()
