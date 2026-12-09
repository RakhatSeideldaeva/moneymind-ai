"""Read expense files (CSV or Excel) and bring them to one format.

Output columns: date (datetime64), description (str), amount (float, tenge, positive = money spent).
"""

from __future__ import annotations

import io
import re
from pathlib import Path

import pandas as pd

DATE_NAMES = {"date", "дата", "күні", "transaction date", "дата операции", "operation date"}
DESC_NAMES = {"description", "описание", "детали", "details", "merchant", "сипаттама", "назначение", "operation"}
AMOUNT_NAMES = {"amount", "сумма", "сома", "sum", "сумма операции", "amount (kzt)", "сумма, ₸", "сумма (kzt)"}


class LoaderError(ValueError):
    """Raised when a file cannot be turned into an expense table."""


def _find_column(columns, names: set[str]) -> str | None:
    for col in columns:
        if str(col).strip().lower() in names:
            return col
    return None


def parse_amount(value) -> float:
    """Turn '- 2 500,50 ₸', '-2500.5', 2500 into a float. Returns NaN if impossible."""
    if isinstance(value, (int, float)):
        return float(value)
    if value is None:
        return float("nan")
    text = str(value).strip()
    negative = text.startswith("-") or text.startswith("−")
    text = re.sub(r"[^\d,.]", "", text)  # drop currency signs, spaces, minus
    if not text:
        return float("nan")
    if "," in text and "." in text:
        text = text.replace(",", "")  # 1,234.56
    else:
        text = text.replace(",", ".")  # 1234,56
    try:
        number = float(text)
    except ValueError:
        return float("nan")
    return -number if negative else number


def parse_dates(col: pd.Series) -> pd.Series:
    """ISO dates (2026-11-05) are read as year-month-day; everything else day-first (05.11.2026, 05/11/26).

    A single dayfirst=True for all formats is wrong: it reads 2026-11-05 as 11 May.
    """
    if pd.api.types.is_datetime64_any_dtype(col):
        return col
    text = col.astype(str).str.strip()
    iso = text.str.match(r"^\d{4}-\d{2}-\d{2}")
    out = pd.Series(pd.NaT, index=col.index, dtype="datetime64[ns]")
    out[iso] = pd.to_datetime(text[iso].str[:10], format="%Y-%m-%d", errors="coerce")
    for fmt in ("%d.%m.%Y", "%d.%m.%y", "%d/%m/%Y", "%d/%m/%y"):
        rest = out.isna() & ~iso
        if not rest.any():
            break
        out[rest] = pd.to_datetime(text[rest].str[:10].str.split(" ").str[0], format=fmt, errors="coerce")
    return out


def _read_raw(source, filename: str | None) -> pd.DataFrame:
    name = (filename or str(source)).lower()
    if name.endswith((".xlsx", ".xls")):
        return pd.read_excel(source)
    if isinstance(source, (bytes, bytearray)):
        source = io.BytesIO(source)
    # sep=None lets pandas detect ',' or ';'
    return pd.read_csv(source, sep=None, engine="python", encoding="utf-8-sig")


def normalize(raw: pd.DataFrame) -> pd.DataFrame:
    """Map a raw table with any of the known column names to date/description/amount."""
    date_col = _find_column(raw.columns, DATE_NAMES)
    desc_col = _find_column(raw.columns, DESC_NAMES)
    amount_col = _find_column(raw.columns, AMOUNT_NAMES)
    missing = [n for n, c in [("date", date_col), ("description", desc_col), ("amount", amount_col)] if c is None]
    if missing:
        raise LoaderError(f"Could not find column(s): {', '.join(missing)}. Found: {list(raw.columns)}")

    df = pd.DataFrame({
        "date": parse_dates(raw[date_col]),
        "description": raw[desc_col].astype(str).str.strip(),
        "amount": raw[amount_col].map(parse_amount),
    })
    df = df.dropna(subset=["date", "amount"])

    # Bank statements use signed amounts: spending is negative, income positive.
    # Plain expense lists use only positive numbers.
    if (df["amount"] < 0).any():
        df = df[df["amount"] < 0].copy()
        df["amount"] = -df["amount"]
    df = df[df["amount"] > 0]

    if df.empty:
        raise LoaderError("The file has no expense rows.")
    return df.sort_values("date").reset_index(drop=True)


def load_expenses(source, filename: str | None = None) -> pd.DataFrame:
    """Load a CSV/XLSX path, bytes or file-like object into the standard format."""
    if isinstance(source, (str, Path)):
        filename = filename or str(source)
    try:
        raw = _read_raw(source, filename)
    except Exception as exc:  # pandas raises many different errors
        raise LoaderError(f"Could not read the file: {exc}") from exc
    return normalize(raw)
