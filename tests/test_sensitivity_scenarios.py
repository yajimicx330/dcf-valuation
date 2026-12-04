import pytest

from dcf_valuation.assumptions import ModelSettings
from dcf_valuation.model import run_dcf
from dcf_valuation.scenarios import build_scenarios, run_scenarios
from dcf_valuation.sensitivity import sensitivity_table


def test_sensitivity_center_equals_base(simple):
    s = ModelSettings()
    r = run_dcf(simple, s)
    t = sensitivity_table(r, s)
    mid = s.sensitivity_size // 2
    assert t.wacc_values[mid] == pytest.approx(r.wacc.wacc)
    assert t.growth_values[mid] == pytest.approx(simple.terminal_growth)
    assert t.values[mid][mid] == pytest.approx(r.value_per_share)


def test_sensitivity_monotonic_and_invalid_cells(simple):
    s = ModelSettings(sensitivity_wacc_step=0.03, sensitivity_growth_step=0.02)
    t = sensitivity_table(run_dcf(simple, s), s)
    # higher WACC -> lower value (column for g = 2%)
    col = [row[2] for row in t.values if row[2] is not None]
    assert col == sorted(col, reverse=True)
    # WACC 3% vs g 6% -> undefined
    assert t.values[0][4] is None


def test_default_scenarios_ordered(simple):
    res = run_scenarios(build_scenarios(simple))
    assert res["bear"].value_per_share < res["base"].value_per_share < res["bull"].value_per_share
    assert res["base"].assumptions == simple


def test_custom_scenarios_and_validation(simple):
    sc = build_scenarios(simple, {"bull": {"stage1_growth": 0.5}})
    assert sc["bull"].stage1_growth == 0.5
    assert sc["bear"] == simple
    with pytest.raises(ValueError):
        build_scenarios(simple, {"crazy": {}})
