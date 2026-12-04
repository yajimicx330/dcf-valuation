"""Weighted average cost of capital (CAPM cost of equity + after-tax cost of debt)."""

from __future__ import annotations

from dataclasses import dataclass

from .assumptions import Assumptions


@dataclass(frozen=True)
class WaccResult:
    cost_of_equity: float
    after_tax_cost_of_debt: float
    equity_value: float  # market value of equity (millions)
    debt_value: float
    equity_weight: float
    debt_weight: float
    computed_wacc: float
    wacc: float  # the rate actually used (override if given)


def cost_of_equity(risk_free_rate: float, beta: float, equity_risk_premium: float) -> float:
    """CAPM: Re = Rf + beta * ERP."""
    return risk_free_rate + beta * equity_risk_premium


def compute_wacc(a: Assumptions) -> WaccResult:
    re = cost_of_equity(a.risk_free_rate, a.beta, a.equity_risk_premium)
    rd = a.cost_of_debt * (1 - a.tax_rate)
    e = a.shares_outstanding * a.current_price
    d = a.total_debt
    total = e + d
    if total <= 0:
        raise ValueError("股权市值 + 债务 必须大于 0，无法计算 WACC 权重")
    we, wd = e / total, d / total
    computed = we * re + wd * rd
    used = a.wacc_override if a.wacc_override is not None else computed
    return WaccResult(re, rd, e, d, we, wd, computed, used)
