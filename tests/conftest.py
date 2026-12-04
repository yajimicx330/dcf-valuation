import pytest

from dcf_valuation.assumptions import Assumptions


@pytest.fixture
def simple() -> Assumptions:
    """Small hand-checkable case. WACC by CAPM = 9% (see test_wacc)."""
    return Assumptions(
        base_fcf=100.0,
        stage1_growth=0.10,
        terminal_growth=0.02,
        risk_free_rate=0.04,
        beta=1.5,
        equity_risk_premium=0.05,
        cost_of_debt=0.05,
        tax_rate=0.20,
        total_debt=50.0,
        cash=30.0,
        shares_outstanding=10.0,
        current_price=10.0,
    )
