"""Bear / base / bull scenario analysis."""

from __future__ import annotations

from typing import Any, Mapping

from .assumptions import FIELD_INFO, Assumptions, ModelSettings
from .model import DCFResult, run_dcf

SCENARIO_KEYS = ("bear", "base", "bull")
SCENARIO_LABELS = {"bear": "悲观", "base": "基准", "bull": "乐观"}


def validate_scenario_overrides(scenarios: Mapping[str, Mapping[str, Any]]) -> None:
    bad = set(scenarios) - set(SCENARIO_KEYS)
    if bad:
        raise ValueError(f"情景名称只能是 {SCENARIO_KEYS}，收到 {sorted(bad)}")
    for name, ov in scenarios.items():
        unknown = set(ov) - set(FIELD_INFO)
        if unknown:
            raise ValueError(f"情景 {name} 含未知参数 {sorted(unknown)}")


def default_scenario_overrides(base: Assumptions) -> dict[str, dict[str, float]]:
    """Used when the user defines no scenarios: stage-1 growth x0.6 / x1.4,
    terminal growth -/+ 0.5 percentage points."""
    return {
        "bear": {
            "stage1_growth": base.stage1_growth * 0.6,
            "terminal_growth": base.terminal_growth - 0.005,
        },
        "base": {},
        "bull": {
            "stage1_growth": base.stage1_growth * 1.4,
            "terminal_growth": base.terminal_growth + 0.005,
        },
    }


def build_scenarios(
    base: Assumptions, overrides: Mapping[str, Mapping[str, Any]] | None = None
) -> dict[str, Assumptions]:
    if overrides is None:
        overrides = default_scenario_overrides(base)
    validate_scenario_overrides(overrides)
    return {k: base.with_overrides(overrides.get(k, {})) for k in SCENARIO_KEYS}


def run_scenarios(
    scenarios: Mapping[str, Assumptions], settings: ModelSettings | None = None
) -> dict[str, DCFResult]:
    return {k: run_dcf(a, settings) for k, a in scenarios.items()}
