"""Fetch financial data with yfinance and derive default assumptions from it.

Everything is converted to millions (shares in millions) so it matches the model.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Callable

MILLION = 1_000_000

# Fallbacks used when a value cannot be fetched or looks unusable.
DEFAULT_RISK_FREE = 0.045
DEFAULT_ERP = 0.055
DEFAULT_TAX = 0.21
DEFAULT_TERMINAL_GROWTH = 0.03
STAGE1_GROWTH_CAP = (0.0, 0.30)  # derived default is clamped to this range

HISTORY_ROWS = {
    "营业收入 Revenue": ("income", "Total Revenue"),
    "净利润 Net Income": ("income", "Net Income"),
    "经营现金流 Operating Cash Flow": ("cashflow", "Operating Cash Flow"),
    "资本开支 CapEx": ("cashflow", "Capital Expenditure"),
    "自由现金流 FCF": ("cashflow", "Free Cash Flow"),
}


@dataclass
class FinancialData:
    ticker: str
    name: str = ""
    currency: str = ""
    financial_currency: str = ""
    current_price: float | None = None
    shares_outstanding: float | None = None  # millions
    total_debt: float | None = None  # millions
    cash: float | None = None  # millions
    beta: float | None = None
    risk_free_rate: float | None = None
    tax_rate: float | None = None
    interest_expense: float | None = None  # millions
    # metric label -> {fiscal year label -> value in millions}, newest first
    history: dict[str, dict[str, float]] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)

    @property
    def latest_fcf(self) -> float | None:
        fcf = self.history.get("自由现金流 FCF", {})
        if fcf:
            return next(iter(fcf.values()))
        ocf = self.history.get("经营现金流 Operating Cash Flow", {})
        capex = self.history.get("资本开支 CapEx", {})
        if ocf and capex:
            return next(iter(ocf.values())) + next(iter(capex.values()))  # capex is negative
        return None

    def revenue_cagr(self) -> float | None:
        rev = [v for v in self.history.get("营业收入 Revenue", {}).values() if v and v > 0]
        if len(rev) < 2:
            return None
        newest, oldest = rev[0], rev[-1]
        return (newest / oldest) ** (1 / (len(rev) - 1)) - 1

    def default_assumptions(self) -> dict[str, Any]:
        """Default values for every assumption that can be derived (None if unknown)."""
        cagr = self.revenue_cagr()
        g1 = None
        if cagr is not None:
            lo, hi = STAGE1_GROWTH_CAP
            g1 = min(max(cagr, lo), hi)
        rf = self.risk_free_rate if self.risk_free_rate is not None else DEFAULT_RISK_FREE
        cod = None
        if self.interest_expense and self.total_debt:
            cod = abs(self.interest_expense) / self.total_debt
            if not 0 < cod < 0.25:
                cod = None
        if cod is None:
            cod = rf + 0.01
        tax = self.tax_rate if self.tax_rate is not None and 0 <= self.tax_rate < 0.5 else DEFAULT_TAX
        return {
            "base_fcf": self.latest_fcf,
            "stage1_growth": g1,
            "terminal_growth": DEFAULT_TERMINAL_GROWTH,
            "risk_free_rate": rf,
            "beta": self.beta if self.beta is not None else 1.0,
            "equity_risk_premium": DEFAULT_ERP,
            "cost_of_debt": cod,
            "tax_rate": tax,
            "wacc_override": None,
            "total_debt": self.total_debt if self.total_debt is not None else 0.0,
            "cash": self.cash if self.cash is not None else 0.0,
            "shares_outstanding": self.shares_outstanding,
            "current_price": self.current_price,
        }


def _clean(x: Any) -> float | None:
    try:
        f = float(x)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(f) or math.isinf(f) else f


def _millions(x: Any) -> float | None:
    f = _clean(x)
    return None if f is None else f / MILLION


def _row(df: Any, name: str) -> dict[str, float]:
    """Extract one statement row as {fiscal year: value in millions}, newest first."""
    if df is None or getattr(df, "empty", True) or name not in df.index:
        return {}
    out: dict[str, float] = {}
    for col in df.columns:  # yfinance returns newest column first
        v = _millions(df.loc[name, col])
        if v is not None:
            label = col.strftime("FY%Y-%m") if hasattr(col, "strftime") else str(col)
            out[label] = v
    return out


def fetch(ticker: str, ticker_factory: Callable[[str], Any] | None = None) -> FinancialData:
    """Fetch data for ``ticker``. ``ticker_factory`` defaults to ``yfinance.Ticker``
    (injectable for tests)."""
    if ticker_factory is None:
        import yfinance as yf

        ticker_factory = yf.Ticker
    t = ticker_factory(ticker)
    info = t.info or {}
    if not info or (info.get("regularMarketPrice") is None and info.get("currentPrice") is None):
        raise RuntimeError(f"无法获取 {ticker} 的行情数据，请检查股票代码或网络连接")

    fd = FinancialData(
        ticker=ticker.upper(),
        name=info.get("longName") or info.get("shortName") or ticker.upper(),
        currency=info.get("currency") or "",
        financial_currency=info.get("financialCurrency") or info.get("currency") or "",
        current_price=_clean(info.get("currentPrice") or info.get("regularMarketPrice")),
        shares_outstanding=_millions(
            info.get("impliedSharesOutstanding") or info.get("sharesOutstanding")
        ),
        total_debt=_millions(info.get("totalDebt")),
        cash=_millions(info.get("totalCash")),
        beta=_clean(info.get("beta")),
    )
    if fd.financial_currency and fd.currency and fd.financial_currency != fd.currency:
        fd.warnings.append(
            f"财报货币 ({fd.financial_currency}) 与股价货币 ({fd.currency}) 不同，"
            "请手动换算 base_fcf / total_debt / cash 或 current_price"
        )

    statements = {"income": t.income_stmt, "cashflow": t.cashflow}
    for label, (stmt, row) in HISTORY_ROWS.items():
        values = _row(statements[stmt], row)
        if values:
            fd.history[label] = values

    tax_rows = _row(statements["income"], "Tax Rate For Calcs")
    if tax_rows:
        fd.tax_rate = next(iter(tax_rows.values())) * MILLION  # undo the /1e6 applied by _row
    ie = _row(statements["income"], "Interest Expense")
    if ie:
        fd.interest_expense = next(iter(ie.values()))

    fd.risk_free_rate = _fetch_risk_free(ticker_factory)
    if fd.risk_free_rate is None:
        fd.warnings.append(f"无法获取 10 年期美债收益率，使用默认无风险利率 {DEFAULT_RISK_FREE:.2%}")
    if fd.latest_fcf is None:
        fd.warnings.append("无法获取自由现金流，请在配置中手动设置 base_fcf")
    return fd


def _fetch_risk_free(ticker_factory: Callable[[str], Any]) -> float | None:
    """10-year US Treasury yield from ^TNX (quoted in percent)."""
    try:
        info = ticker_factory("^TNX").info or {}
        v = _clean(info.get("regularMarketPrice") or info.get("previousClose"))
    except Exception:  # network / parsing problems: fall back to default
        return None
    if v is None or not 0 < v < 20:
        return None
    return v / 100
