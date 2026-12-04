"""Pure DCF calculation core (no I/O).

Three-stage model:
  * stage 1: FCF grows at ``stage1_growth`` for ``stage1_years``
  * stage 2: growth fades linearly from ``stage1_growth`` to ``terminal_growth``
    over ``stage2_years`` (set it to 0 for a classic two-stage model)
  * terminal value: Gordon growth on the final projected FCF
Cash flows are discounted at end of year.
"""

from __future__ import annotations

from dataclasses import dataclass

from .assumptions import Assumptions, ModelSettings
from .wacc import WaccResult, compute_wacc


@dataclass(frozen=True)
class DCFResult:
    assumptions: Assumptions
    wacc: WaccResult
    years: list[int]
    stages: list[int]
    growth_rates: list[float]
    fcfs: list[float]
    discount_factors: list[float]
    present_values: list[float]
    sum_pv_fcf: float
    terminal_value: float
    pv_terminal_value: float
    enterprise_value: float
    equity_value: float
    value_per_share: float
    upside: float  # value_per_share / current_price - 1

    @property
    def terminal_value_share(self) -> float:
        """Share of enterprise value coming from the terminal value."""
        return self.pv_terminal_value / self.enterprise_value if self.enterprise_value else float("nan")


def growth_path(g1: float, g_terminal: float, stage1_years: int, stage2_years: int) -> list[float]:
    """Year-by-year growth rates. Stage 2 year k (1..n2) = g1 + (gT - g1) * k / n2."""
    path = [g1] * stage1_years
    path += [g1 + (g_terminal - g1) * k / stage2_years for k in range(1, stage2_years + 1)]
    return path


def project_fcf(base_fcf: float, growth_rates: list[float]) -> list[float]:
    out, fcf = [], base_fcf
    for g in growth_rates:
        fcf *= 1 + g
        out.append(fcf)
    return out


def terminal_value(last_fcf: float, discount_rate: float, g_terminal: float) -> float:
    if discount_rate <= g_terminal:
        raise ValueError(
            f"折现率 ({discount_rate:.2%}) 必须大于永续增长率 ({g_terminal:.2%})，否则终值无意义"
        )
    return last_fcf * (1 + g_terminal) / (discount_rate - g_terminal)


def value_per_share_from_fcfs(
    fcfs: list[float],
    discount_rate: float,
    g_terminal: float,
    total_debt: float,
    cash: float,
    shares: float,
) -> float:
    """Per-share value for a fixed FCF path (used by the sensitivity table)."""
    n = len(fcfs)
    pv = sum(f / (1 + discount_rate) ** t for t, f in enumerate(fcfs, start=1))
    pv += terminal_value(fcfs[-1], discount_rate, g_terminal) / (1 + discount_rate) ** n
    return (pv - total_debt + cash) / shares


def run_dcf(a: Assumptions, settings: ModelSettings | None = None) -> DCFResult:
    settings = settings or ModelSettings()
    if a.shares_outstanding <= 0:
        raise ValueError("流通股本必须大于 0")
    w = compute_wacc(a)
    r = w.wacc
    growth = growth_path(a.stage1_growth, a.terminal_growth, settings.stage1_years, settings.stage2_years)
    fcfs = project_fcf(a.base_fcf, growth)
    years = list(range(1, len(fcfs) + 1))
    stages = [1] * settings.stage1_years + [2] * settings.stage2_years
    dfs = [1 / (1 + r) ** t for t in years]
    pvs = [f * d for f, d in zip(fcfs, dfs)]
    tv = terminal_value(fcfs[-1], r, a.terminal_growth)
    pv_tv = tv * dfs[-1]
    ev = sum(pvs) + pv_tv
    equity = ev - a.total_debt + a.cash
    vps = equity / a.shares_outstanding
    upside = vps / a.current_price - 1 if a.current_price else float("nan")
    return DCFResult(
        assumptions=a,
        wacc=w,
        years=years,
        stages=stages,
        growth_rates=growth,
        fcfs=fcfs,
        discount_factors=dfs,
        present_values=pvs,
        sum_pv_fcf=sum(pvs),
        terminal_value=tv,
        pv_terminal_value=pv_tv,
        enterprise_value=ev,
        equity_value=equity,
        value_per_share=vps,
        upside=upside,
    )
