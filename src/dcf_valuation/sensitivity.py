"""WACC x terminal-growth sensitivity grid.

The projected FCF path is held at the base case; only the discount rate and the
terminal growth rate (used in the terminal value) vary. The exported Excel sheet uses
exactly the same formula, so the two always agree.
"""

from __future__ import annotations

from dataclasses import dataclass

from .assumptions import ModelSettings
from .model import DCFResult, value_per_share_from_fcfs


@dataclass(frozen=True)
class SensitivityTable:
    wacc_values: list[float]  # rows
    growth_values: list[float]  # columns
    values: list[list[float | None]]  # None where WACC <= g


def grid(center: float, step: float, size: int) -> list[float]:
    half = size // 2
    return [center + step * k for k in range(-half, half + 1)]


def sensitivity_table(result: DCFResult, settings: ModelSettings | None = None) -> SensitivityTable:
    settings = settings or ModelSettings()
    a = result.assumptions
    waccs = grid(result.wacc.wacc, settings.sensitivity_wacc_step, settings.sensitivity_size)
    gs = grid(a.terminal_growth, settings.sensitivity_growth_step, settings.sensitivity_size)
    rows = []
    for w in waccs:
        row: list[float | None] = []
        for g in gs:
            if w <= g:
                row.append(None)
            else:
                row.append(
                    value_per_share_from_fcfs(
                        result.fcfs, w, g, a.total_debt, a.cash, a.shares_outstanding
                    )
                )
        rows.append(row)
    return SensitivityTable(waccs, gs, rows)
