"""Categorize transactions: LLM in batches, keyword rules as baseline and fallback."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pandas as pd

from . import CATEGORIES
from .llm import get_client, get_model

CACHE_PATH = Path(".cache/categories.json")
BATCH_SIZE = 25

KEYWORDS: dict[str, list[str]] = {
    "food": ["magnum", "small", "galmart", "anvar", "метро", "metro c&c", "продукты", "базар", "рынок",
             "arbuz", "супермаркет", "минимаркет", "grocery", "toimart", "dixi"],
    "cafe": ["кафе", "cafe", "coffee", "кофе", "starbucks", "kfc", "mcdonald", "burger", "pizza", "пицца",
             "glovo", "wolt", "chocofood", "yandex eda", "яндекс еда", "доставка еды", "lanzhou", "шаурма",
             "donerci", "restaurant", "ресторан", "столовая", "tomyumbar", "bahandi"],
    "transport": ["yandex go", "яндекс go", "taxi", "такси", "onay", "автобус", "метрополитен",
                  "indrive", "uber", "азс", "fuel", "helios", "qazaq oil", "sinooil"],
    "shopping": ["wildberries", "ozon", "kaspi магазин", "kaspi shop", "lc waikiki", "zara", "h&m", "sulpak",
                 "technodom", "mechta", "flip.kz", "lamoda", "одежда", "ikea", "fix price"],
    "subscriptions": ["netflix", "spotify", "yandex plus", "яндекс плюс", "icloud", "google one", "youtube premium",
                      "chatgpt", "подписка", "subscription", "beeline", "kcell", "activ", "tele2", "altel"],
    "education": ["coursera", "udemy", "книга", "books", "меломан", "marwin", "печать", "ксерокс", "print",
                  "narxoz", "курс", "duolingo", "stepik"],
    "health": ["аптека", "pharmacy", "europharma", "биосфера", "клиника", "clinic", "стоматолог", "invitro",
               "фитнес", "fitness", "gym"],
    "entertainment": ["kinopark", "chaplin", "кинотеатр", "cinema", "steam", "playstation", "концерт",
                      "ticketon", "kassir", "боулинг", "квест", "karaoke", "караоке"],
}


def keyword_category(description: str) -> str:
    """Rule-based category: first category whose keyword appears in the description."""
    text = description.lower()
    for category, words in KEYWORDS.items():
        if any(w in text for w in words):
            return category
    return "other"


def _load_cache() -> dict[str, str]:
    if CACHE_PATH.exists():
        return json.loads(CACHE_PATH.read_text(encoding="utf-8"))
    return {}


def _save_cache(cache: dict[str, str]) -> None:
    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    CACHE_PATH.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")


PROMPT = """You categorize bank transactions of a student in Kazakhstan.
Allowed categories: {cats}.
Definitions: food = groceries and supermarkets; cafe = cafes, restaurants, fast food, food delivery;
transport = taxi, public transport, fuel; shopping = clothes, electronics, marketplaces, household goods;
subscriptions = streaming, music, cloud storage, mobile plans; education = courses, books, printing, tuition;
health = pharmacy, doctors, gym; entertainment = cinema, games, concerts, events; other = transfers and anything else.
Descriptions may be in Russian, Kazakh or English.
Return ONLY a JSON object mapping each id to one category, e.g. {{"0": "food", "1": "cafe"}}.

Transactions:
{items}"""


def parse_llm_json(text: str, n: int) -> dict[int, str]:
    """Extract {id: category} from the model output; invalid ids or categories are dropped."""
    match = re.search(r"\{.*\}", text or "", re.DOTALL)
    if not match:
        return {}
    try:
        data = json.loads(match.group(0))
    except json.JSONDecodeError:
        return {}
    result = {}
    for k, v in data.items():
        try:
            i = int(k)
        except (TypeError, ValueError):
            continue
        cat = str(v).strip().lower()
        if 0 <= i < n and cat in CATEGORIES:
            result[i] = cat
    return result


def llm_categorize(descriptions: list[str], client=None, model: str | None = None, use_cache: bool = True) -> list[str]:
    """Categorize descriptions with the LLM. Unknown or failed items fall back to keyword rules."""
    cache = _load_cache() if use_cache else {}
    keys = [d.strip().lower() for d in descriptions]
    todo = sorted({k for k in keys if k not in cache})
    if todo:
        client = client or get_client()
        model = model or get_model()
        for start in range(0, len(todo), BATCH_SIZE):
            batch = todo[start:start + BATCH_SIZE]
            items = "\n".join(f"{i}: {d}" for i, d in enumerate(batch))
            try:
                resp = client.chat.completions.create(
                    model=model,
                    temperature=0,
                    messages=[{"role": "user", "content": PROMPT.format(cats=", ".join(CATEGORIES), items=items)}],
                )
                parsed = parse_llm_json(resp.choices[0].message.content, len(batch))
            except Exception:
                parsed = {}
            for i, d in enumerate(batch):
                if i in parsed:
                    cache[d] = parsed[i]
            if use_cache:
                _save_cache(cache)
    return [cache.get(k) or keyword_category(k) for k in keys]


def categorize(df: pd.DataFrame, use_llm: bool = True, client=None) -> pd.DataFrame:
    """Return a copy of df with a `category` column."""
    out = df.copy()
    if use_llm:
        out["category"] = llm_categorize(out["description"].tolist(), client=client)
    else:
        out["category"] = out["description"].map(keyword_category)
    return out
