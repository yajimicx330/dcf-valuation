"""Valuation assumptions: defaults derived from fetched data, merged with user overrides.

All monetary amounts are in **millions** of the reporting currency; share counts are in
millions of shares; the share price is per share. Rates are decimals (0.05 == 5%).
"""

from __future__ import annotations

from dataclasses import dataclass, fields, replace
from pathlib import Path
from typing import Any, Mapping

import yaml

# key -> (Chinese label, kind, note). kind drives formatting: money / pct / num / price
FIELD_INFO: dict[str, tuple[str, str, str]] = {
    "base_fcf": ("基期自由现金流 (百万)", "money", "最近一个财年 FCF = 经营现金流 − 资本开支"),
    "stage1_growth": ("阶段1 增长率", "pct", "高速增长期每年 FCF 增长率"),
    "terminal_growth": ("永续增长率", "pct", "终值阶段的长期增长率，通常不高于长期 GDP 增速"),
    "risk_free_rate": ("无风险利率", "pct", "通常取 10 年期美国国债收益率"),
    "beta": ("Beta", "num", "股票相对市场的波动系数"),
    "equity_risk_premium": ("市场风险溢价 ERP", "pct", "股票市场相对无风险利率的超额回报"),
    "cost_of_debt": ("税前债务成本", "pct", "利息费用 / 总债务"),
    "tax_rate": ("税率", "pct", "有效税率"),
    "wacc_override": ("WACC 覆盖值 (可空)", "pct", "填写后直接使用该值，忽略 CAPM 计算的 WACC"),
    "total_debt": ("总债务 (百万)", "money", "计算股权价值时扣除"),
    "cash": ("现金及短期投资 (百万)", "money", "计算股权价值时加回"),
    "shares_outstanding": ("流通股本 (百万股)", "money", ""),
    "current_price": ("当前股价", "price", "用于计算股权市值权重和上涨空间"),
}

OPTIONAL_FIELDS = {"wacc_override"}


@dataclass(frozen=True)
class Assumptions:
    base_fcf: float
    stage1_growth: float
    terminal_growth: float
    risk_free_rate: float
    beta: float
    equity_risk_premium: float
    cost_of_debt: float
    tax_rate: float
    total_debt: float
    cash: float
    shares_outstanding: float
    current_price: float
    wacc_override: float | None = None

    def with_overrides(self, overrides: Mapping[str, Any]) -> "Assumptions":
        _check_keys(overrides)
        return replace(self, **{k: _num(k, v) for k, v in overrides.items()})

    @classmethod
    def from_dict(cls, values: Mapping[str, Any]) -> "Assumptions":
        _check_keys(values)
        missing = [k for k in FIELD_INFO if k not in OPTIONAL_FIELDS and values.get(k) is None]
        if missing:
            raise ValueError("缺少必要的假设参数 (missing assumptions): " + ", ".join(missing))
        return cls(**{k: _num(k, v) for k, v in values.items()})

    def to_dict(self) -> dict[str, float | None]:
        return {f.name: getattr(self, f.name) for f in fields(self)}


@dataclass(frozen=True)
class ModelSettings:
    stage1_years: int = 5
    stage2_years: int = 5
    sensitivity_wacc_step: float = 0.01
    sensitivity_growth_step: float = 0.005
    sensitivity_size: int = 5  # odd number: grid is size x size centred on the base case

    def __post_init__(self) -> None:
        if self.stage1_years < 1:
            raise ValueError("stage1_years 必须 >= 1")
        if self.stage2_years < 0:
            raise ValueError("stage2_years 必须 >= 0")
        if self.sensitivity_size < 1 or self.sensitivity_size % 2 == 0:
            raise ValueError("sensitivity_size 必须是正奇数")

    @property
    def total_years(self) -> int:
        return self.stage1_years + self.stage2_years


@dataclass
class Config:
    """Contents of a YAML config file."""

    overrides: dict[str, Any]
    scenarios: dict[str, dict[str, Any]] | None
    settings: ModelSettings


SETTINGS_KEYS = {f.name for f in fields(ModelSettings)}


def load_config(path: str | Path) -> Config:
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    if not isinstance(raw, dict):
        raise ValueError(f"{path}: 配置文件顶层必须是映射 (mapping)")
    unknown = set(raw) - {"ticker", "assumptions", "scenarios", "settings"}
    if unknown:
        raise ValueError(f"{path}: 未知的配置项 {sorted(unknown)}")
    overrides = raw.get("assumptions") or {}
    _check_keys(overrides)
    scenarios = raw.get("scenarios")
    if scenarios is not None:
        from .scenarios import validate_scenario_overrides

        scenarios = {k: (v or {}) for k, v in scenarios.items()}
        validate_scenario_overrides(scenarios)
    settings_raw = raw.get("settings") or {}
    bad = set(settings_raw) - SETTINGS_KEYS
    if bad:
        raise ValueError(f"{path}: 未知的 settings 项 {sorted(bad)}")
    return Config(overrides=overrides, scenarios=scenarios, settings=ModelSettings(**settings_raw))


def _check_keys(values: Mapping[str, Any]) -> None:
    unknown = set(values) - set(FIELD_INFO)
    if unknown:
        raise ValueError(
            f"未知的假设参数 (unknown assumptions): {sorted(unknown)}; 可用: {list(FIELD_INFO)}"
        )


def _num(key: str, value: Any) -> float | None:
    if value is None:
        if key in OPTIONAL_FIELDS:
            return None
        raise ValueError(f"{key} 不能为空")
    try:
        return float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{key} 必须是数字，收到 {value!r}") from None
