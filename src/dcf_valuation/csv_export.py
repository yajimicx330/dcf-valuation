"""Plain-value CSV export (UTF-8 with BOM so Excel shows Chinese correctly)."""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Mapping

from .model import DCFResult
from .scenarios import SCENARIO_KEYS, SCENARIO_LABELS
from .sensitivity import SensitivityTable


def _r(x: float | None, nd: int = 4) -> float | str:
    return "N/A" if x is None else round(x, nd)


def export_csv(
    path: str | Path,
    ticker: str,
    results: Mapping[str, DCFResult],
    sensitivity: SensitivityTable,
) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    base = results["base"]
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow([f"{ticker} DCF 估值 (基准情景，金额单位：百万)"])
        w.writerow([])
        w.writerow(["年份", "阶段", "增长率", "FCF", "折现因子", "FCF现值"])
        for t, s, g, fcf, d, pv in zip(base.years, base.stages, base.growth_rates, base.fcfs,
                                        base.discount_factors, base.present_values):
            w.writerow([t, s, _r(g), _r(fcf, 2), _r(d, 6), _r(pv, 2)])
        w.writerow([])
        w.writerow(["项目", "数值"])
        for label, v in [
            ("WACC", base.wacc.wacc), ("股权成本", base.wacc.cost_of_equity),
            ("永续增长率", base.assumptions.terminal_growth),
            ("预测期FCF现值合计", base.sum_pv_fcf), ("终值", base.terminal_value),
            ("终值现值", base.pv_terminal_value), ("企业价值", base.enterprise_value),
            ("股权价值", base.equity_value), ("每股内在价值", base.value_per_share),
            ("当前股价", base.assumptions.current_price), ("上涨空间", base.upside),
            ("终值占比", base.terminal_value_share),
        ]:
            w.writerow([label, _r(v)])
        w.writerow([])
        w.writerow(["情景", "阶段1增长率", "永续增长率", "WACC", "企业价值", "每股内在价值", "上涨空间"])
        for k in SCENARIO_KEYS:
            r = results[k]
            w.writerow([SCENARIO_LABELS[k], _r(r.assumptions.stage1_growth), _r(r.assumptions.terminal_growth),
                        _r(r.wacc.wacc), _r(r.enterprise_value, 2), _r(r.value_per_share), _r(r.upside)])
        w.writerow([])
        w.writerow(["敏感性：每股内在价值 (行=WACC, 列=永续增长率)"])
        w.writerow(["WACC \\ g"] + [_r(g) for g in sensitivity.growth_values])
        for wacc, row in zip(sensitivity.wacc_values, sensitivity.values):
            w.writerow([_r(wacc)] + [_r(v, 2) for v in row])
    return path
