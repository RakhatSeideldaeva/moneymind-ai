import json
from types import SimpleNamespace

import pandas as pd

from eval.run_eval import extract_answer, is_correct
from moneymind.agent import MoneyAgent, run_tool
from moneymind.categorize import keyword_category, llm_categorize, parse_llm_json


class FakeClient:
    def __init__(self, responses):
        self.responses = list(responses)
        self.requests = []
        self.chat = self
        self.completions = self

    def create(self, **kwargs):
        self.requests.append(kwargs)
        return SimpleNamespace(choices=[SimpleNamespace(message=self.responses.pop(0))])


def make_text(content):
    return SimpleNamespace(content=content, tool_calls=None)


def make_call(name, args, id_="c1"):
    return SimpleNamespace(
        content="",
        tool_calls=[SimpleNamespace(id=id_, function=SimpleNamespace(name=name, arguments=json.dumps(args)))],
    )


DF = pd.DataFrame({
    "date": pd.to_datetime(["2026-11-01", "2026-11-10"]),
    "description": ["Magnum", "Kinopark"],
    "amount": [20000.0, 10000.0],
    "category": ["food", "entertainment"],
})


def test_keyword_rules():
    assert keyword_category("MAGNUM CASH&CARRY") == "food"
    assert keyword_category("Яндекс Go такси") == "transport"
    assert keyword_category("Перевод другу") == "other"


def test_parse_llm_json_rejects_bad_categories():
    out = parse_llm_json('Sure! {"0": "food", "1": "pizza", "2": "Cafe", "9": "food"}', n=3)
    assert out == {0: "food", 2: "cafe"}


def test_llm_categorize_falls_back_to_rules_on_bad_output():
    client = FakeClient([make_text("I cannot do that")])
    res = llm_categorize(["Magnum", "что-то странное"], client=client, model="m", use_cache=False)
    assert res == ["food", "other"]


def test_llm_categorize_uses_model_answer():
    client = FakeClient([make_text('{"0": "cafe", "1": "education"}')])
    out = llm_categorize(["Del Papa", "IELTS registration"], client=client, model="m", use_cache=False)
    assert sorted(out) == ["cafe", "education"]


def test_agent_calls_tools_and_returns_answer():
    client = FakeClient([
        make_call("days_left_in_month", {}),
        make_call("balance_after", {"balance": 50000, "daily_spend": 3000, "days": 20}, "c2"),
        make_text("You will be short by 10 000 ₸.\nANSWER: -10000"),
    ])
    res = MoneyAgent(DF, client=client, model="m").ask("50k, 3000 per day, what is left?")
    assert [c["tool"] for c in res.tool_calls] == ["days_left_in_month", "balance_after"]
    assert res.tool_calls[0]["result"] == 20
    assert res.tool_calls[1]["result"] == -10000
    assert res.steps == 3
    assert client.requests[-1]["messages"][-1]["role"] == "tool"


def test_agent_survives_unknown_tool_and_bad_args():
    assert "error" in run_tool(DF, "unknown_func", {})
    assert "error" in run_tool(DF, "balance_after", {"balance": 1})


def test_agent_stops_after_max_steps():
    client = FakeClient([make_call("total_spent", {}, f"c{i}") for i in range(10)])
    res = MoneyAgent(DF, client=client, model="m").ask("loop forever")
    assert res.steps == 5 and "could not finish" in res.answer


def test_answer_parsing():
    assert extract_answer("text\nANSWER: 208 250 ₸") == 208250
    assert extract_answer("ANSWER: 6000,5") == 6000.5
    assert extract_answer("ANSWER: Food (77,720)", "category") == "food (77,720)"
    assert is_correct(20000, 20000.4, "number") and not is_correct(20000, 20002.0, "number")
    assert is_correct("food", "food (77,720)", "category")


def test_keywords_match_rules():
    assert keyword_category("Метрополитен Алматы") == "transport"
    assert keyword_category("Метро C&C") == "food"
    assert keyword_category("Sprint") == "other"
    assert keyword_category("Smallville") == "other"
    assert keyword_category("Small супермаркет") == "food"
    assert keyword_category("Activity park") == "other"
    assert keyword_category("Кафешка у дома") == "cafe"
