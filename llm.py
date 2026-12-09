"""OpenRouter client. The key is read from the environment only."""

from __future__ import annotations

import os

from dotenv import load_dotenv

load_dotenv()

BASE_URL = "https://openrouter.ai/api/v1"
# Free models change often: check https://openrouter.ai/models?max_price=0&supported_parameters=tools
DEFAULT_MODEL = "openai/gpt-oss-20b:free"


def get_model() -> str:
    return os.getenv("MONEYMIND_MODEL", DEFAULT_MODEL)


def has_key() -> bool:
    return bool(os.getenv("OPENROUTER_API_KEY"))


def get_client():
    """Return an OpenAI-compatible client for OpenRouter, or raise if no key is set."""
    from openai import OpenAI

    key = os.getenv("OPENROUTER_API_KEY")
    if not key:
        raise RuntimeError("OPENROUTER_API_KEY is not set. Copy .env.example to .env and add your key.")
    return OpenAI(base_url=BASE_URL, api_key=key, max_retries=3)
