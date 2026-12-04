import pytest

from dcf_valuation.wacc import compute_wacc, cost_of_equity


def test_cost_of_equity():
    assert cost_of_equity(0.04, 1.5, 0.05) == pytest.approx(0.115)


def test_wacc_by_hand(simple):
    w = compute_wacc(simple)
    # Re = 11.5%, Rd after tax = 4%, E = 100, D = 50
    assert w.equity_weight == pytest.approx(2 / 3)
    assert w.debt_weight == pytest.approx(1 / 3)
    assert w.computed_wacc == pytest.approx(2 / 3 * 0.115 + 1 / 3 * 0.04)
    assert w.wacc == pytest.approx(0.09)


def test_wacc_override(simple):
    w = compute_wacc(simple.with_overrides({"wacc_override": 0.12}))
    assert w.wacc == 0.12
    assert w.computed_wacc == pytest.approx(0.09)
