from typer.testing import CliRunner

from dcf_valuation.cli import app

CONFIG = """
assumptions:
  base_fcf: 100
  stage1_growth: 0.1
  terminal_growth: 0.02
  risk_free_rate: 0.04
  beta: 1.5
  equity_risk_premium: 0.05
  cost_of_debt: 0.05
  tax_rate: 0.2
  total_debt: 50
  cash: 30
  shares_outstanding: 10
  current_price: 10
scenarios:
  bear: {stage1_growth: 0.05}
  base: {}
  bull: {stage1_growth: 0.2}
settings:
  stage1_years: 4
  stage2_years: 3
"""


def test_cli_offline(tmp_path):
    cfg = tmp_path / "c.yaml"
    cfg.write_text(CONFIG, encoding="utf-8")
    result = CliRunner().invoke(app, ["test", "--no-fetch", "-c", str(cfg), "-o", str(tmp_path),
                                      "--wacc", "0.08"])
    assert result.exit_code == 0, result.output
    assert (tmp_path / "TEST_dcf.xlsx").exists() and (tmp_path / "TEST_dcf.csv").exists()
    assert "WACC 8.00%" in result.output


def test_cli_offline_missing_values(tmp_path):
    result = CliRunner().invoke(app, ["test", "--no-fetch", "-o", str(tmp_path)])
    assert result.exit_code != 0
