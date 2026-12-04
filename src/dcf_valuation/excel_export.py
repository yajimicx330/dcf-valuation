"""Write a live, formula-driven Excel workbook.

Every number on the WACC / DCF / 敏感性 sheets is an Excel formula that traces back to
the yellow input cells on the 假设 sheet, so changing any input (or switching the
scenario in 假设!B2) recalculates the whole model inside Excel.
"""

from __future__ import annotations

from pathlib import Path
from typing import Mapping

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.worksheet import Worksheet

from .assumptions import FIELD_INFO, Assumptions, ModelSettings
from .data import FinancialData
from .model import DCFResult
from .scenarios import SCENARIO_KEYS, SCENARIO_LABELS

S_ASSUMP, S_WACC, S_DCF, S_SENS, S_SCEN, S_HIST = "假设", "WACC", "DCF", "敏感性", "情景", "历史数据"

INPUT_FILL = PatternFill("solid", fgColor="FFF2CC")
HEADER_FILL = PatternFill("solid", fgColor="1F4E78")
HEADER_FONT = Font(bold=True, color="FFFFFF")
KEY_FILL = PatternFill("solid", fgColor="E2EFDA")
CENTER_FILL = PatternFill("solid", fgColor="C6E0B4")
INFO_FILL = PatternFill("solid", fgColor="EDEDED")
TITLE_FONT = Font(bold=True, size=14)
BOLD = Font(bold=True)
THIN = Side(style="thin", color="BFBFBF")
BOX = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)

FORMATS = {"money": "#,##0", "pct": "0.00%", "num": "0.000", "price": "#,##0.00"}

# Layout of the 假设 sheet
A_SCEN_CELL = "$B$2"
A_INDEX_CELL = "$B$3"
A_HEADER_ROW = 5
A_FIRST_ROW = 6
A_ROWS = {key: A_FIRST_ROW + i for i, key in enumerate(FIELD_INFO)}
A_SETTINGS_ROW = A_FIRST_ROW + len(FIELD_INFO) + 1
A_STEP_W_ROW = A_SETTINGS_ROW + 2
A_STEP_G_ROW = A_SETTINGS_ROW + 3

WACC_USED = f"{S_WACC}!$B$16"


def _a(key: str) -> str:
    """Absolute reference to the *active* value of an assumption."""
    return f"'{S_ASSUMP}'!$B${A_ROWS[key]}"


def _header(ws: Worksheet, row: int, values: list[str], start_col: int = 1) -> None:
    for i, v in enumerate(values):
        c = ws.cell(row=row, column=start_col + i, value=v)
        c.fill, c.font, c.border = HEADER_FILL, HEADER_FONT, BOX
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)


def _put(ws: Worksheet, ref: str, value, fmt: str | None = None, fill=None, font=None) -> None:
    c = ws[ref]
    c.value = value
    c.border = BOX
    if fmt:
        c.number_format = fmt
    if fill:
        c.fill = fill
    if font:
        c.font = font


def export_excel(
    path: str | Path,
    ticker: str,
    scenarios: Mapping[str, Assumptions],
    results: Mapping[str, DCFResult],
    settings: ModelSettings,
    data: FinancialData | None = None,
) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()
    _assumptions_sheet(wb.active, ticker, scenarios, settings)
    _wacc_sheet(wb.create_sheet(S_WACC))
    _dcf_sheet(wb.create_sheet(S_DCF), settings)
    _sensitivity_sheet(wb.create_sheet(S_SENS), settings)
    _scenario_sheet(wb.create_sheet(S_SCEN), results)
    _history_sheet(wb.create_sheet(S_HIST), data)
    wb.calculation.fullCalcOnLoad = True  # ask Excel to recalculate when opened
    wb.save(path)
    return path


def _assumptions_sheet(
    ws: Worksheet, ticker: str, scenarios: Mapping[str, Assumptions], settings: ModelSettings
) -> None:
    ws.title = S_ASSUMP
    ws["A1"] = f"{ticker} DCF 估值模型 — 假设 (金额单位：百万；黄色单元格可修改)"
    ws["A1"].font = TITLE_FONT
    ws["A2"], ws["A3"] = "当前情景", "情景序号"
    ws["A2"].font = BOLD
    _put(ws, "B2", SCENARIO_LABELS["base"], fill=INPUT_FILL, font=BOLD)
    ws["C2"] = "← 下拉切换 悲观/基准/乐观，整个模型实时重算"
    first, last = get_column_letter(3), get_column_letter(2 + len(SCENARIO_KEYS))
    hdr = f"${first}${A_HEADER_ROW}:${last}${A_HEADER_ROW}"
    _put(ws, "B3", f"=MATCH({A_SCEN_CELL},{hdr},0)")
    dv = DataValidation(
        type="list",
        formula1='"' + ",".join(SCENARIO_LABELS[k] for k in SCENARIO_KEYS) + '"',
        allow_blank=False,
    )
    ws.add_data_validation(dv)
    dv.add("B2")

    _header(
        ws, A_HEADER_ROW, ["参数", "当前使用"] + [SCENARIO_LABELS[k] for k in SCENARIO_KEYS] + ["说明"]
    )
    for key, row in A_ROWS.items():
        label, kind, note = FIELD_INFO[key]
        fmt = FORMATS[kind]
        _put(ws, f"A{row}", label)
        rng = f"${first}{row}:${last}{row}"
        pick = f"INDEX({rng},1,{A_INDEX_CELL})"
        _put(ws, f"B{row}", f'=IF({pick}="","",{pick})', fmt, fill=KEY_FILL, font=BOLD)
        for j, sk in enumerate(SCENARIO_KEYS):
            _put(ws, f"{get_column_letter(3 + j)}{row}", getattr(scenarios[sk], key), fmt, fill=INPUT_FILL)
        ws[f"F{row}"] = note

    r = A_SETTINGS_ROW
    ws[f"A{r}"] = "模型结构"
    ws[f"A{r}"].font = BOLD
    _put(ws, f"A{r + 1}", "阶段1 年数 / 阶段2 年数")
    _put(ws, f"B{r + 1}", f"{settings.stage1_years} / {settings.stage2_years}", fill=INFO_FILL)
    ws[f"C{r + 1}"] = "修改年数需重新运行 dcf 命令 (--stage1-years / --stage2-years)"
    _put(ws, f"A{A_STEP_W_ROW}", "敏感性表 WACC 步长")
    _put(ws, f"B{A_STEP_W_ROW}", settings.sensitivity_wacc_step, FORMATS["pct"], fill=INPUT_FILL)
    _put(ws, f"A{A_STEP_G_ROW}", "敏感性表 永续增长率 步长")
    _put(ws, f"B{A_STEP_G_ROW}", settings.sensitivity_growth_step, FORMATS["pct"], fill=INPUT_FILL)

    ws.column_dimensions["A"].width = 26
    for col in "BCDE":
        ws.column_dimensions[col].width = 15
    ws.column_dimensions["F"].width = 50
    ws.freeze_panes = "B6"


def _wacc_sheet(ws: Worksheet) -> None:
    ws["A1"] = "WACC 计算 (CAPM)"
    ws["A1"].font = TITLE_FONT
    p, m = FORMATS["pct"], FORMATS["money"]
    rows = [
        (3, "无风险利率 Rf", f"={_a('risk_free_rate')}", p),
        (4, "Beta", f"={_a('beta')}", FORMATS["num"]),
        (5, "市场风险溢价 ERP", f"={_a('equity_risk_premium')}", p),
        (6, "股权成本 Re = Rf + β × ERP", "=B3+B4*B5", p),
        (7, "税前债务成本 Rd", f"={_a('cost_of_debt')}", p),
        (8, "税率 T", f"={_a('tax_rate')}", p),
        (9, "税后债务成本 Rd × (1 − T)", "=B7*(1-B8)", p),
        (10, "股权市值 E = 股本 × 股价", f"={_a('shares_outstanding')}*{_a('current_price')}", m),
        (11, "总债务 D", f"={_a('total_debt')}", m),
        (12, "股权权重 E / (D + E)", "=B10/(B10+B11)", p),
        (13, "债务权重 D / (D + E)", "=B11/(B10+B11)", p),
        (14, "计算所得 WACC", "=B12*B6+B13*B9", p),
        (15, "WACC 覆盖值", f'=IF({_a("wacc_override")}="","",{_a("wacc_override")})', p),
        (16, "采用的 WACC", '=IF(B15="",B14,B15)', p),
    ]
    for row, label, formula, fmt in rows:
        _put(ws, f"A{row}", label)
        _put(ws, f"B{row}", formula, fmt)
    for ref in ("A16", "B16"):
        ws[ref].fill, ws[ref].font = KEY_FILL, BOLD
    ws.column_dimensions["A"].width = 32
    ws.column_dimensions["B"].width = 18


def _dcf_sheet(ws: Worksheet, settings: ModelSettings) -> None:
    n1, n2, n = settings.stage1_years, settings.stage2_years, settings.total_years
    ws["A1"] = "现金流折现 (金额单位：百万)"
    ws["A1"].font = TITLE_FONT
    _header(ws, 3, ["年份"] + [f"第{t}年" for t in range(1, n + 1)])
    labels = {4: "年份序号 t", 5: "阶段", 6: "增长率", 7: "自由现金流 FCF", 8: "折现因子", 9: "FCF 现值"}
    for row, label in labels.items():
        _put(ws, f"A{row}", label, font=BOLD)
    g1, gt = _a("stage1_growth"), _a("terminal_growth")
    for t in range(1, n + 1):
        col = get_column_letter(t + 1)
        prev = get_column_letter(t)
        _put(ws, f"{col}4", t)
        _put(ws, f"{col}5", "阶段1" if t <= n1 else "阶段2")
        if t <= n1:
            growth = f"={g1}"
        else:
            k = t - n1
            growth = f"={g1}+({gt}-{g1})*{k}/{n2}"
        _put(ws, f"{col}6", growth, FORMATS["pct"])
        base = _a("base_fcf") if t == 1 else f"{prev}7"
        _put(ws, f"{col}7", f"={base}*(1+{col}6)", FORMATS["money"])
        _put(ws, f"{col}8", f"=1/(1+{WACC_USED})^{col}4", "0.0000")
        _put(ws, f"{col}9", f"={col}7*{col}8", FORMATS["money"])
        ws.column_dimensions[col].width = 13

    last = get_column_letter(n + 1)
    p, m = FORMATS["pct"], FORMATS["money"]
    summary = [
        (11, "WACC", f"={WACC_USED}", p),
        (12, "永续增长率", f"={gt}", p),
        (13, "预测期 FCF 现值合计", f"=SUM(B9:{last}9)", m),
        (14, f"终值 (第{n}年末)", f"=IF(B11<=B12,NA(),{last}7*(1+B12)/(B11-B12))", m),
        (15, "终值现值", f"=B14*{last}8", m),
        (16, "企业价值 EV", "=B13+B15", m),
        (17, "减：总债务", f"={_a('total_debt')}", m),
        (18, "加：现金", f"={_a('cash')}", m),
        (19, "股权价值", "=B16-B17+B18", m),
        (20, "流通股本 (百万股)", f"={_a('shares_outstanding')}", m),
        (21, "每股内在价值", "=B19/B20", FORMATS["price"]),
        (22, "当前股价", f"={_a('current_price')}", FORMATS["price"]),
        (23, "上涨空间", "=B21/B22-1", p),
        (24, "终值占企业价值比例", "=B15/B16", p),
    ]
    for row, label, formula, fmt in summary:
        _put(ws, f"A{row}", label)
        _put(ws, f"B{row}", formula, fmt)
    for ref in ("A21", "B21", "A23", "B23"):
        ws[ref].fill, ws[ref].font = KEY_FILL, BOLD
    ws.column_dimensions["A"].width = 24
    ws.freeze_panes = "B4"


def _sensitivity_sheet(ws: Worksheet, settings: ModelSettings) -> None:
    n, size = settings.total_years, settings.sensitivity_size
    half = size // 2
    last = get_column_letter(n + 1)
    ws["A1"] = "敏感性分析：每股内在价值 (行 = WACC，列 = 永续增长率)"
    ws["A1"].font = TITLE_FONT
    ws["A2"] = "预测期 FCF 保持当前情景不变，仅改变折现率和终值增长率；中心格 = 当前情景结果"
    _put(ws, "A4", "WACC ↓  /  g →", font=BOLD, fill=INFO_FILL)
    step_w = f"'{S_ASSUMP}'!$B${A_STEP_W_ROW}"
    step_g = f"'{S_ASSUMP}'!$B${A_STEP_G_ROW}"
    for j in range(size):
        col = get_column_letter(j + 2)
        _put(ws, f"{col}4", f"={_a('terminal_growth')}+({j - half})*{step_g}", FORMATS["pct"],
             fill=HEADER_FILL, font=HEADER_FONT)
        ws.column_dimensions[col].width = 13
    fcf_row = f"{S_DCF}!$B$7:${last}$7"
    t_row = f"{S_DCF}!$B$4:${last}$4"
    fcf_last, t_last = f"{S_DCF}!${last}$7", f"{S_DCF}!${last}$4"
    debt, cash, shares = _a("total_debt"), _a("cash"), _a("shares_outstanding")
    for i in range(size):
        row = 5 + i
        _put(ws, f"A{row}", f"={WACC_USED}+({i - half})*{step_w}", FORMATS["pct"],
             fill=HEADER_FILL, font=HEADER_FONT)
        for j in range(size):
            col = get_column_letter(j + 2)
            w, g = f"$A{row}", f"{col}$4"
            formula = (
                f'=IF({w}<={g},"N/A",(SUMPRODUCT({fcf_row}/(1+{w})^{t_row})'
                f"+{fcf_last}*(1+{g})/({w}-{g})/(1+{w})^{t_last}-{debt}+{cash})/{shares})"
            )
            fill = CENTER_FILL if (i == half and j == half) else None
            _put(ws, f"{col}{row}", formula, FORMATS["price"], fill=fill)
    ws.column_dimensions["A"].width = 18


def _scenario_sheet(ws: Worksheet, results: Mapping[str, DCFResult]) -> None:
    ws["A1"] = "情景分析"
    ws["A1"].font = TITLE_FONT
    ws["A2"] = "下表为生成时的计算快照；最后一行实时跟随 '假设'!B2 选择的情景"
    cols = ["情景", "阶段1增长率", "永续增长率", "WACC", "企业价值", "股权价值", "每股内在价值", "上涨空间"]
    fmts = [None, "pct", "pct", "pct", "money", "money", "price", "pct"]
    _header(ws, 4, cols)
    row = 5
    for k in SCENARIO_KEYS:
        r = results[k]
        vals = [SCENARIO_LABELS[k], r.assumptions.stage1_growth, r.assumptions.terminal_growth,
                r.wacc.wacc, r.enterprise_value, r.equity_value, r.value_per_share, r.upside]
        for j, (v, f) in enumerate(zip(vals, fmts)):
            _put(ws, f"{get_column_letter(j + 1)}{row}", v, FORMATS.get(f) if f else None)
        row += 1
    live = [f"='{S_ASSUMP}'!{A_SCEN_CELL}&\" (实时)\"", f"={_a('stage1_growth')}",
            f"={_a('terminal_growth')}", f"={WACC_USED}", f"={S_DCF}!B16", f"={S_DCF}!B19",
            f"={S_DCF}!B21", f"={S_DCF}!B23"]
    for j, (v, f) in enumerate(zip(live, fmts)):
        _put(ws, f"{get_column_letter(j + 1)}{row}", v, FORMATS.get(f) if f else None, fill=KEY_FILL, font=BOLD)
    for j in range(len(cols)):
        ws.column_dimensions[get_column_letter(j + 1)].width = 16


def _history_sheet(ws: Worksheet, data: FinancialData | None) -> None:
    ws["A1"] = "历史财务数据 (来源：Yahoo Finance，金额单位：百万)"
    ws["A1"].font = TITLE_FONT
    if data is None:
        ws["A3"] = "未抓取数据 (--no-fetch 模式)"
        return
    info = [
        ("公司", data.name), ("代码", data.ticker), ("股价货币", data.currency),
        ("财报货币", data.financial_currency), ("股价", data.current_price),
        ("流通股本 (百万股)", data.shares_outstanding), ("总债务", data.total_debt),
        ("现金及短期投资", data.cash), ("Beta", data.beta), ("10年期美债收益率", data.risk_free_rate),
    ]
    for i, (k, v) in enumerate(info):
        _put(ws, f"A{3 + i}", k)
        _put(ws, f"B{3 + i}", v)
    start = 3 + len(info) + 1
    years: list[str] = []
    for series in data.history.values():
        for y in series:
            if y not in years:
                years.append(y)
    years.sort(reverse=True)
    _header(ws, start, ["指标"] + years)
    for i, (label, series) in enumerate(data.history.items()):
        r = start + 1 + i
        _put(ws, f"A{r}", label)
        for j, y in enumerate(years):
            _put(ws, f"{get_column_letter(j + 2)}{r}", series.get(y), FORMATS["money"])
    ws.column_dimensions["A"].width = 30
    for j in range(len(years) + 1):
        ws.column_dimensions[get_column_letter(j + 2)].width = 14
    if data.warnings:
        r = start + len(data.history) + 2
        ws[f"A{r}"] = "提示"
        ws[f"A{r}"].font = BOLD
        for i, w in enumerate(data.warnings):
            ws[f"A{r + 1 + i}"] = w
