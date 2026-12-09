import io

import pandas as pd
import pytest

from moneymind.loader import LoaderError, load_expenses, parse_amount, parse_dates


@pytest.mark.parametrize("raw, expected", [
    ("- 2 500,50 ₸", -2500.5), ("2500", 2500.0), (1490, 1490.0), ("1,234.56", 1234.56), ("+ 60 000,00 ₸", 60000.0),
])
def test_parse_amount(raw, expected):
    assert parse_amount(raw) == expected


def test_parse_amount_garbage_is_nan():
    assert pd.isna(parse_amount("abc"))


def test_iso_dates_are_not_read_day_first():
    # bug found during development: dayfirst=True turned 2026-11-05 into 11 May
    d = parse_dates(pd.Series(["2026-11-05", "2026-11-20"]))
    assert list(d.dt.month) == [11, 11] and list(d.dt.day) == [5, 20]


def test_day_first_dates():
    d = parse_dates(pd.Series(["05.11.26", "20.11.2026", "03/11/2026"]))
    assert list(d.dt.day) == [5, 20, 3] and set(d.dt.month) == {11}


def test_simple_csv():
    csv = b"date,description,amount\n2026-11-01,Magnum,5000\n2026-11-02,Yandex Go,1200\n"
    df = load_expenses(csv, filename="x.csv")
    assert list(df.columns) == ["date", "description", "amount"]
    assert df["amount"].sum() == 6200


def test_bank_statement_drops_income_and_flips_sign():
    csv = "Дата;Сумма;Операция;Детали\n01.10.26;- 1 250,00 ₸;Покупка;Yandex Go\n05.10.26;+ 60 000,00 ₸;Пополнение;Стипендия\n"
    df = load_expenses(csv.encode("utf-8"), filename="s.csv")
    assert len(df) == 1 and df.loc[0, "amount"] == 1250 and df.loc[0, "description"] == "Yandex Go"


def test_excel_with_kazakh_headers(tmp_path):
    path = tmp_path / "kz.xlsx"
    pd.DataFrame({"Күні": ["01.09.2026"], "Сипаттама": ["Small"], "Сома": [900]}).to_excel(path, index=False)
    df = load_expenses(path)
    assert df.loc[0, "amount"] == 900 and df.loc[0, "date"].month == 9


def test_missing_columns_gives_clear_error():
    with pytest.raises(LoaderError, match="amount"):
        load_expenses(b"date,description\n2026-11-01,x\n", filename="x.csv")


@pytest.mark.parametrize("name", ["data/november_2026.csv", "data/statement_ru.csv", "data/expenses_kz.xlsx"])
def test_sample_files_load(name):
    df = load_expenses(name)
    assert len(df) > 20 and (df["amount"] > 0).all()
