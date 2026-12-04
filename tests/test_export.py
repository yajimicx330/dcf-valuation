"""Export tests. The cross-check recalculates the workbook with LibreOffice (skipped if
it is not installed) and checks every formula result against the Python model."""

import csv
import shutil
import subprocess

import pytest
from openpyxl import load_workbook

from dcf_valuation.assumptions import ModelSettings
from dcf_valuation.csv_export import export_csv
from dcf_valuation.excel_export import export_excel
from dcf_valuation.scenarios import build_scenarios, run_scenarios
from dcf_valuation.sensitivity import sensitivity_table

SOFFICE = shutil.which("soffice") or shutil.which("libreoffice")


def _build(simple, tmp_path):
    s = ModelSettings(stage1_years=3, stage2_years=2)
    sc = build_scenarios(simple)
    res = run_scenarios(sc, s)
    path = export_excel(tmp_path / "m.xlsx", "TEST", sc, res, s)
    return s, sc, res, path


def _recalc(path, outdir):
    subprocess.run([SOFFICE, "--headless", "--calc", "--convert-to", "xlsx", "--outdir", str(outdir),
                    str(path)], check=True, capture_output=True, timeout=180)
    return load_workbook(outdir / path.name, data_only=True)


def test_workbook_structure(simple, tmp_path):
    _, _, _, path = _build(simple, tmp_path)
    wb = load_workbook(path)
    assert wb.sheetnames == ["假设", "WACC", "DCF", "敏感性", "情景", "历史数据"]
    assert str(wb["DCF"]["B21"].value).startswith("=")  # per-share value is a formula


@pytest.mark.skipif(SOFFICE is None, reason="LibreOffice not installed")
@pytest.mark.parametrize("scenario,label", [("base", "基准"), ("bull", "乐观")])
def test_excel_formulas_match_python(simple, tmp_path, scenario, label):
    s, _, res, path = _build(simple, tmp_path)
    wb = load_workbook(path)
    wb["假设"]["B2"] = label  # switch scenario like a user would
    wb.save(path)
    out = tmp_path / "recalc"
    out.mkdir()
    v = _recalc(path, out)
    r = res[scenario]
    assert v["WACC"]["B16"].value == pytest.approx(r.wacc.wacc)
    assert v["DCF"]["B16"].value == pytest.approx(r.enterprise_value)
    assert v["DCF"]["B21"].value == pytest.approx(r.value_per_share)
    sens = sensitivity_table(r, s)
    for i, row in enumerate(sens.values):
        for j, expected in enumerate(row):
            got = v["敏感性"].cell(row=5 + i, column=2 + j).value
            assert got == ("N/A" if expected is None else pytest.approx(expected))


def test_csv_is_utf8_sig(simple, tmp_path):
    s, _, res, _ = _build(simple, tmp_path)
    p = export_csv(tmp_path / "m.csv", "TEST", res, sensitivity_table(res["base"], s))
    raw = p.read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf")
    rows = list(csv.reader(p.open(encoding="utf-8-sig")))
    assert any(r and r[0] == "每股内在价值" for r in rows)
