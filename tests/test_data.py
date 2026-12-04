from types import SimpleNamespace

import pandas as pd
import pytest

from dcf_valuation.data import fetch

COLS = [pd.Timestamp("2025-01-31"), pd.Timestamp("2024-01-31"), pd.Timestamp("2023-01-31")]


def fake_factory(symbol):
    if symbol == "^TNX":
        return SimpleNamespace(info={"regularMarketPrice": 4.2})
    income = pd.DataFrame(
        {c: v for c, v in zip(COLS, [[400e6, 100e6, 0.15, 8e6], [200e6, 50e6, 0.15, 8e6],
                                     [100e6, 20e6, 0.15, 8e6]])},
        index=["Total Revenue", "Net Income", "Tax Rate For Calcs", "Interest Expense"],
    )
    cashflow = pd.DataFrame(
        {c: v for c, v in zip(COLS, [[150e6, -30e6, 120e6], [80e6, -20e6, 60e6], [40e6, -10e6, 30e6]])},
        index=["Operating Cash Flow", "Capital Expenditure", "Free Cash Flow"],
    )
    info = {"currentPrice": 50.0, "sharesOutstanding": 10e6, "totalDebt": 100e6,
            "totalCash": 60e6, "beta": 1.2, "currency": "USD", "longName": "Fake Corp"}
    return SimpleNamespace(info=info, income_stmt=income, cashflow=cashflow)


def test_fetch_converts_to_millions_and_derives_defaults():
    fd = fetch("fake", ticker_factory=fake_factory)
    assert fd.ticker == "FAKE"
    assert fd.shares_outstanding == 10 and fd.total_debt == 100 and fd.cash == 60
    assert fd.latest_fcf == 120
    assert fd.risk_free_rate == pytest.approx(0.042)
    assert fd.tax_rate == pytest.approx(0.15)
    assert fd.revenue_cagr() == pytest.approx(1.0)  # 100 -> 400 over 2 years
    d = fd.default_assumptions()
    assert d["stage1_growth"] == 0.30  # capped
    assert d["cost_of_debt"] == pytest.approx(0.08)
    assert d["base_fcf"] == 120
    assert fd.warnings == []


def test_fetch_bad_ticker():
    with pytest.raises(RuntimeError):
        fetch("x", ticker_factory=lambda s: SimpleNamespace(info={}))
