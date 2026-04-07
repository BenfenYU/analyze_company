---
name: "financial-three-statements"
description: "使用akshare获取上市公司的财务三表、基本信息、分红历史、股本变动和每日行情数据。当用户需要收集某个公司的完整财务和市场数据时调用。"
---

# 财务数据收集

这个skill用于收集上市公司的完整财务和市场数据。

## 数据类型

| 类型 | 说明 | 文件命名 |
|-----|------|---------|
| 资产负债表 | 年度数据 | `{company}_balance_sheet_annual.csv` |
| 利润表 | 年度数据 | `{company}_income_statement_annual.csv` |
| 现金流量表 | 年度数据 | `{company}_cash_flow_annual.csv` |
| 基本信息 | 当前数据 | `{company}_basic_info.csv` |
| 分红历史 | 历史分红 | `{company}_dividend_history.csv` |
| 股本变动 | 股本变化 | `{company}_share_change_history.csv` |
| 每日行情 | 含历史市值 | `{company}_daily_history.csv` |

## 使用方法

### 步骤1：导入模块

直接使用 `financial_utils.py` 模块：

```python
from financial_utils import fetch_all_financial_statements, fetch_stock_market_data

# 获取财务三表
fetch_all_financial_statements("公司名称", "股票代码")

# 获取市场数据（含历史市值）
fetch_stock_market_data("公司名称", "股票代码")
```

### 步骤2：股票代码

常用股票代码映射：

```python
COMPANY_CODES = {
    "福耀玻璃": "600660",
    "招商银行": "600036",
    "贵州茅台": "600519",
    # 可继续添加
}
```

### 步骤3：数据保存位置

所有数据保存在 `data/{公司名称}/` 目录下

## akshare 函数参考

| 数据类型 | akshare 函数 |
|---------|------------|
| 资产负债表 | `ak.stock_financial_debt_ths(symbol=代码)` |
| 利润表 | `ak.stock_financial_benefit_ths(symbol=代码)` |
| 现金流量表 | `ak.stock_financial_cash_ths(symbol=代码)` |
| 基本信息 | `ak.stock_individual_info_em(symbol=代码)` |
| 分红历史 | `ak.stock_dividend_cninfo(symbol=代码)` |
| 股本变动 | `ak.stock_share_change_cninfo(symbol=代码)` |
| 每日行情 | `ak.stock_zh_a_daily(symbol=sh/代码)` |

## 数据处理

1. **年度报告筛选**：报告期以 "-12-31" 结尾
2. **市值计算**：收盘价 × 总股本
3. **单位转换**：市值从"元"转为"亿元"

## 调用场景

当用户说以下内容时，调用此skill：
- "帮我收集XXX公司的财务数据"
- "获取XXX的资产负债表、利润表和现金流量表"
- "XXX公司的历史市值"
- "XXX公司的分红历史"
- "收集XXX公司的所有财务和市场数据"

## 完整示例

```python
from financial_utils import fetch_all_financial_statements, fetch_stock_market_data

# 方式1：获取财务三表
result = fetch_all_financial_statements("fuyao", "600660")

# 方式2：获取市场数据（含历史市值、股本等）
result = fetch_stock_market_data("fuyao", "600660")

# 方式3：获取全部数据
fetch_all_financial_statements("fuyao", "600660")
fetch_stock_market_data("fuyao", "600660")
```

## 输出文件

```
data/fuyao/
├── fuyao_balance_sheet_annual.csv      # 资产负债表
├── fuyao_income_statement_annual.csv   # 利润表
├── fuyao_cash_flow_annual.csv          # 现金流量表
├── fuyao_basic_info.csv                # 基本信息
├── fuyao_dividend_history.csv          # 分红历史
├── fuyao_share_change_history.csv       # 股本变动
└── fuyao_daily_history.csv              # 每日行情（含历史市值）
```
