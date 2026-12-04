"""Command-line entry point: ``dcf NVDA [--config file.yaml] [--wacc 0.09] ...``"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import Optional

import typer

from .assumptions import Assumptions, ModelSettings, load_config
from .csv_export import export_csv
from .excel_export import export_excel
from .scenarios import SCENARIO_KEYS, SCENARIO_LABELS, build_scenarios, run_scenarios
from .sensitivity import sensitivity_table

app = typer.Typer(add_completion=False, help="现金流折现 (DCF) 股票估值工具")


@app.command()
def run(
    ticker: str = typer.Argument(..., help="股票代码，例如 NVDA"),
    config: Optional[Path] = typer.Option(None, "--config", "-c", help="YAML 配置文件 (覆盖假设 / 定义情景)"),
    output_dir: Path = typer.Option(Path("output"), "--output-dir", "-o", help="输出目录"),
    growth: Optional[float] = typer.Option(None, "--growth", help="阶段1 增长率，如 0.25"),
    terminal_growth: Optional[float] = typer.Option(None, "--terminal-growth", help="永续增长率，如 0.03"),
    wacc: Optional[float] = typer.Option(None, "--wacc", help="直接指定 WACC (覆盖 CAPM 计算)"),
    base_fcf: Optional[float] = typer.Option(None, "--base-fcf", help="基期自由现金流 (百万)"),
    stage1_years: Optional[int] = typer.Option(None, "--stage1-years", help="高速增长期年数"),
    stage2_years: Optional[int] = typer.Option(None, "--stage2-years", help="过渡期年数 (0 = 两阶段模型)"),
    no_fetch: bool = typer.Option(False, "--no-fetch", help="不联网抓取，所有假设来自配置文件"),
) -> None:
    """抓取财务数据 → 合并假设 → 运行 DCF → 导出 Excel (带公式) 和 CSV。"""
    cfg = load_config(config) if config else None
    settings = cfg.settings if cfg else ModelSettings()
    if stage1_years is not None:
        settings = replace(settings, stage1_years=stage1_years)
    if stage2_years is not None:
        settings = replace(settings, stage2_years=stage2_years)

    # Layering: fetched defaults < config "assumptions" < CLI flags < per-scenario overrides
    data = None
    values: dict = {}
    if not no_fetch:
        from .data import fetch

        typer.echo(f"正在从 Yahoo Finance 获取 {ticker.upper()} 数据 ...")
        try:
            data = fetch(ticker)
        except Exception as e:  # noqa: BLE001 - report any fetch failure cleanly
            raise typer.BadParameter(f"数据获取失败：{e}（可使用 --no-fetch 并在配置文件中提供全部假设）")
        values.update(data.default_assumptions())
        for w in data.warnings:
            typer.secho(f"提示：{w}", fg=typer.colors.YELLOW)
    if cfg:
        values.update(cfg.overrides)
    cli = {"stage1_growth": growth, "terminal_growth": terminal_growth, "wacc_override": wacc,
           "base_fcf": base_fcf}
    values.update({k: v for k, v in cli.items() if v is not None})

    try:
        base = Assumptions.from_dict(values)
        scenarios = build_scenarios(base, cfg.scenarios if cfg else None)
        results = run_scenarios(scenarios, settings)
        sens = sensitivity_table(results["base"], settings)
    except ValueError as e:
        raise typer.BadParameter(str(e))

    stem = output_dir / f"{ticker.upper()}_dcf"
    xlsx = export_excel(stem.with_suffix(".xlsx"), ticker.upper(), scenarios, results, settings, data)
    csv_path = export_csv(stem.with_suffix(".csv"), ticker.upper(), results, sens)

    _print_summary(ticker.upper(), results)
    typer.echo(f"\nExcel 模型 (带公式): {xlsx}\nCSV (数值):         {csv_path}")


def _print_summary(ticker: str, results) -> None:
    b = results["base"]
    a = b.assumptions
    typer.echo(f"\n=== {ticker} DCF 估值 (基准情景，金额单位：百万) ===")
    typer.echo(f"WACC {b.wacc.wacc:.2%} | 阶段1增长 {a.stage1_growth:.2%} | 永续增长 {a.terminal_growth:.2%}")
    typer.echo(f"企业价值 {b.enterprise_value:,.0f} | 股权价值 {b.equity_value:,.0f} | "
               f"终值占比 {b.terminal_value_share:.1%}")
    typer.echo(f"\n{'情景':<6}{'每股价值':>12}{'当前股价':>12}{'上涨空间':>10}")
    for k in SCENARIO_KEYS:
        r = results[k]
        typer.echo(f"{SCENARIO_LABELS[k]:<6}{r.value_per_share:>14,.2f}{r.assumptions.current_price:>14,.2f}"
                   f"{r.upside:>12.1%}")


def main() -> None:
    app()


if __name__ == "__main__":
    main()
