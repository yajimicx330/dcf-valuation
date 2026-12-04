# dcf-valuation

用现金流折现法（DCF）给股票估值的命令行工具。输入股票代码后，它会：

1. 从 Yahoo Finance 自动抓取财务数据（自由现金流、股本、债务、现金、Beta、10 年期美债收益率）
2. 生成默认假设。任何一项都可以通过配置文件或命令行覆盖
3. 运行**三阶段 DCF**：高速增长期 → 线性过渡期 → 永续增长
4. 用 **CAPM 计算 WACC**，并输出 **敏感性分析表**（WACC × 永续增长率）和 **悲观/基准/乐观三种情景**
5. 导出一份 **带真实公式的 Excel 模型**（.xlsx）和一份数值 CSV

> 在 Excel 里修改任何一个黄色假设单元格，或在 `假设!B2` 下拉切换情景，整个模型（WACC、DCF、敏感性表）都会实时重算。

*English: a CLI that fetches financials with yfinance, runs a three-stage DCF with a CAPM-based WACC, scenario and sensitivity analysis, and exports a live formula-driven Excel model.*

## 安装

```bash
git clone https://github.com/yajimicx330/dcf-valuation.git
cd dcf-valuation
pip install -e .
```

需要 Python 3.10 及以上版本。

## 使用

```bash
# 全部使用自动抓取的默认假设
dcf NVDA

# 用配置文件覆盖假设、定义情景
dcf NVDA -c examples/nvda.yaml

# 在命令行直接覆盖关键参数
dcf NVDA --growth 0.25 --terminal-growth 0.03 --wacc 0.10
dcf NVDA --stage1-years 5 --stage2-years 0      # 两阶段模型

# 离线：不抓取数据，所有假设都写在配置文件里
dcf MYCO --no-fetch -c my_company.yaml
```

输出文件默认在 `output/` 目录：`NVDA_dcf.xlsx`（带公式的模型）和 `NVDA_dcf.csv`（数值）。

假设的覆盖优先级（后者覆盖前者）：
**自动抓取的默认值 < 配置文件 `assumptions` < 命令行参数 < 配置文件 `scenarios` 中各情景自己的设置**

配置文件的写法见 [`examples/nvda.yaml`](examples/nvda.yaml)。可设置的参数如下：

| 参数 | 含义 | 默认值来源 |
|---|---|---|
| `base_fcf` | 基期自由现金流（百万） | 最近财年 FCF |
| `stage1_growth` | 阶段 1 增长率 | 历史营收 CAGR，截断到 0%–30% |
| `terminal_growth` | 永续增长率 | 3% |
| `risk_free_rate` | 无风险利率 | ^TNX（10 年期美债），失败时取 4.5% |
| `beta` | Beta | Yahoo Finance |
| `equity_risk_premium` | 市场风险溢价 | 5.5% |
| `cost_of_debt` | 税前债务成本 | 利息费用 / 总债务 |
| `tax_rate` | 税率 | 财报有效税率，失败时取 21% |
| `wacc_override` | 直接指定 WACC | 空（使用 CAPM 计算结果） |
| `total_debt` / `cash` | 总债务 / 现金及短期投资（百万） | Yahoo Finance |
| `shares_outstanding` | 流通股本（百万股） | Yahoo Finance |
| `current_price` | 当前股价 | Yahoo Finance |

不定义 `scenarios` 时，工具会自动生成：悲观情景的阶段 1 增长率为基准的 ×0.6、永续增长率 −0.5pp；乐观情景为 ×1.4、+0.5pp。

## 模型说明

- **FCF 预测**：第 t 年 FCF = 上一年 FCF × (1 + gₜ)。阶段 2 的第 k 年（共 n₂ 年），增长率 gₖ = g₁ + (g∞ − g₁) × k / n₂
- **WACC**：Re = Rf + β × ERP；WACC = E/(D+E) × Re + D/(D+E) × Rd × (1 − T)，其中 E 为股权市值
- **终值（Gordon 模型）**：TV = FCFₙ × (1 + g∞) / (WACC − g∞)，要求 WACC > g∞
- **每股价值** = (企业价值 − 总债务 + 现金) / 流通股本。现金流按年末折现
- **敏感性表**：预测期 FCF 保持不变，只改变折现率和终值增长率

### Excel 工作簿结构

| 工作表 | 内容 |
|---|---|
| 假设 | 所有输入：三种情景各占一列（黄色可改），"当前使用"列跟随 B2 选择的情景 |
| WACC | CAPM 与 WACC 计算（全为公式） |
| DCF | 逐年增长率、FCF、折现因子、现值、终值和每股价值（全为公式） |
| 敏感性 | WACC × 永续增长率 矩阵（全为公式，步长可在"假设"表中修改） |
| 情景 | 三种情景的结果快照，外加一行实时结果 |
| 历史数据 | 抓取到的原始财务数据 |

## 注意事项

- 如果财报货币与股价货币不同（例如部分 ADR），工具会给出提示，需要你手动换算
- Yahoo Finance 的数据可能有延迟或缺失，重要参数请自行核对
- DCF 结果对假设高度敏感，请结合敏感性表理解估值区间

## 开发

```bash
pip install -e ".[dev]"
pytest
```

测试包括手算样例校验，以及一个交叉校验：用 LibreOffice 重算导出的 Excel，确认每个公式的结果都与 Python 计算一致（未安装 LibreOffice 时自动跳过）。

## 免责声明

本项目仅用于学习和研究，**不构成任何投资建议**。

## License

[MIT](LICENSE)
