import pytest

from dcf_valuation.assumptions import Assumptions, ModelSettings
from dcf_valuation.model import growth_path, run_dcf


def test_growth_path_fades_linearly_to_terminal():
    assert growth_path(0.3, 0.03, 2, 3) == pytest.approx([0.3, 0.3, 0.21, 0.12, 0.03])
    assert growth_path(0.1, 0.02, 3, 0) == [0.1, 0.1, 0.1]


def test_two_stage_by_hand(simple):
    a = simple.with_overrides({"wacc_override": 0.08})
    r = run_dcf(a, ModelSettings(stage1_years=2, stage2_years=0))
    assert r.fcfs == pytest.approx([110, 121])
    pv = 110 / 1.08 + 121 / 1.08**2
    tv = 121 * 1.02 / (0.08 - 0.02)
    ev = pv + tv / 1.08**2
    assert r.terminal_value == pytest.approx(tv)
    assert r.enterprise_value == pytest.approx(ev)
    assert r.equity_value == pytest.approx(ev - 50 + 30)
    assert r.value_per_share == pytest.approx((ev - 20) / 10)
    assert r.upside == pytest.approx(r.value_per_share / 10 - 1)


def test_three_stage_uses_faded_growth(simple):
    r = run_dcf(simple, ModelSettings(stage1_years=1, stage2_years=2))
    # growth: 10%, 6%, 2%
    assert r.fcfs == pytest.approx([110, 116.6, 118.932])
    assert r.stages == [1, 2, 2]


def test_wacc_must_exceed_terminal_growth(simple):
    with pytest.raises(ValueError, match="必须大于永续增长率"):
        run_dcf(simple.with_overrides({"wacc_override": 0.02}))


def test_from_dict_reports_missing():
    with pytest.raises(ValueError, match="base_fcf"):
        Assumptions.from_dict({"stage1_growth": 0.1})


def test_unknown_override_rejected(simple):
    with pytest.raises(ValueError, match="未知"):
        simple.with_overrides({"growth": 0.1})
