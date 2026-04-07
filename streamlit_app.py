#!/usr/bin/env python3
"""Streamlit 财务看板（三块页面）.

运行方式:
    streamlit run streamlit_app.py

可选环境变量:
    DATA_ROOT=./data/companies
    也可设为 ./data，程序会自动使用 ./data/companies（若存在）。
"""

import os
from typing import Dict, List, Optional, Tuple

import pandas as pd
from fetch_company_financial_data import (
    build_company_output_dir,
    fetch_company_financial_data,
    resolve_stock_code_and_company_name,
)
from fetch_stock_market_data import fetch_and_save_equity_structure, fetch_hist_with_market_cap
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots


DEFAULT_DATA_ROOT = os.path.join("data", "companies")


def get_data_root() -> str:
    """
    数据根目录：每层公司一个子目录（内含 TTM_data、annual_reports）。

    若环境变量 DATA_ROOT 指向 .../data 而真实数据在 .../data/companies 下，
    自动使用后者，避免把文件夹名「companies」误当成公司名。
    """
    raw = os.environ.get("DATA_ROOT", DEFAULT_DATA_ROOT)
    raw = os.path.abspath(os.path.expanduser(raw))
    if not os.path.isdir(raw):
        return raw
    if os.path.basename(raw) != "companies":
        nested = os.path.join(raw, "companies")
        if os.path.isdir(nested):
            return nested
    return raw


def list_companies(data_root: str) -> List[str]:
    if not os.path.isdir(data_root):
        return []
    companies = [
        name
        for name in os.listdir(data_root)
        if os.path.isdir(os.path.join(data_root, name))
    ]
    return sorted(companies)


def get_company_file_paths(data_root: str, company_name: str) -> Dict[str, str]:
    base_dir = os.path.join(data_root, company_name)
    return {
        "income_ttm": os.path.join(
            base_dir, "TTM_data", f"{company_name}_income_statement_TTM.csv"
        ),
        "balance_annual": os.path.join(
            base_dir, "annual_reports", f"{company_name}_balance_sheet.csv"
        ),
        "weekly_hist_mcap": os.path.join(
            base_dir, "market_data", f"{company_name}_weekly_hist_with_mcap.csv"
        ),
        "daily_hist_mcap": os.path.join(
            base_dir, "market_data", f"{company_name}_daily_hist_with_mcap.csv"
        ),
        "equity_structure_gbjg": os.path.join(
            base_dir,
            "market_data",
            f"{company_name}_equity_structure_gbjg_em.csv",
        ),
    }


def company_financial_files_ready(data_root: str, company_name: str) -> bool:
    """看板必填：TTM 利润表 + 年报资产负债表（与 load_company_financial_data 一致）。"""
    paths = get_company_file_paths(data_root, company_name)
    return os.path.isfile(paths["income_ttm"]) and os.path.isfile(paths["balance_annual"])


def company_market_hist_ready(data_root: str, company_name: str) -> bool:
    """第一块可选：周 K 或日 K 含总市值 CSV。"""
    paths = get_company_file_paths(data_root, company_name)
    return os.path.isfile(paths["weekly_hist_mcap"]) or os.path.isfile(
        paths["daily_hist_mcap"]
    )


def resolve_user_fetch_input(user_input: str) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    """
    解析侧栏「拉取」输入。
    返回 (stock_code, resolved_company_name, error_message)；成功时 error_message 为 None。
    """
    from stock_code_mapper import find_company_name_by_code, format_stock_code

    raw = (user_input or "").strip()
    if not raw:
        return None, None, "请输入公司简称、全称或股票代码"

    stock_code, company_name = resolve_stock_code_and_company_name(raw, None)
    if stock_code is not None:
        return stock_code, company_name, None

    low = raw.lower()
    if low.startswith(("sh", "sz", "bj")) and len(low) >= 8:
        sc = f"{low[:2]}{low[2:8]}"
        nm = find_company_name_by_code(sc)
        if nm:
            return sc, nm, None

    digits = "".join(ch for ch in raw if ch.isdigit())
    if len(digits) >= 6:
        six = digits[-6:].zfill(6)
        sc = format_stock_code(six)
        nm = find_company_name_by_code(sc)
        if nm:
            return sc, nm, None

    return None, None, f"无法解析「{raw}」。可尝试完整公司名或 sh600660 形式代码"


def _safe_read_csv(path: str) -> Optional[pd.DataFrame]:
    if not os.path.exists(path):
        return None
    try:
        return pd.read_csv(path)
    except Exception:
        return None


def load_market_data() -> Optional[pd.DataFrame]:
    market_path = os.path.join(os.getcwd(), "a_stock_market_cap.csv")
    return _safe_read_csv(market_path)


def load_hist_with_mcap(
    data_root: str, company_name: str
) -> Optional[pd.DataFrame]:
    """读取 fetch_hist_with_market_cap 生成的行情+总市值 CSV；优先周 K，其次兼容旧版日 K。"""
    paths = get_company_file_paths(data_root, company_name)
    for key in ("weekly_hist_mcap", "daily_hist_mcap"):
        df = _safe_read_csv(paths[key])
        if df is not None and not df.empty:
            return df
    return None


def load_equity_structure_gbjg(
    data_root: str, company_name: str
) -> Optional[pd.DataFrame]:
    """读取 fetch_equity_structure_gbjg_em 生成的股本结构变动表。"""
    path = get_company_file_paths(data_root, company_name)["equity_structure_gbjg"]
    return _safe_read_csv(path)


def prepare_equity_capital_chart_df(
    df_equity: Optional[pd.DataFrame],
    start_date: Optional[pd.Timestamp] = None,
    end_date: Optional[pd.Timestamp] = None,
) -> Tuple[Optional[pd.DataFrame], Optional[str], Optional[str]]:
    """
    股本随变更日期的阶梯序列；流通股本优先列：已流通股份 > 流通股本 > 已上市流通A股。
    返回: (绘图用 DataFrame, 错误信息, 流通股本来源列名)。
    """
    if df_equity is None or df_equity.empty:
        return None, "未找到 equity_structure_gbjg_em 文件，请先拉取行情或运行 fetch_and_save_equity_structure", None
    if "变更日期" not in df_equity.columns or "总股本" not in df_equity.columns:
        return None, "股本结构表缺少列: 变更日期 或 总股本", None

    float_col: Optional[str] = None
    for cand in ("已流通股份", "流通股本", "已上市流通A股"):
        if cand in df_equity.columns:
            float_col = cand
            break
    if float_col is None:
        return None, "股本结构表中无已流通股份 / 流通股本 / 已上市流通A股 列", None

    eq = df_equity.copy()
    eq["变更日期"] = pd.to_datetime(eq["变更日期"], errors="coerce")
    eq["总股本"] = pd.to_numeric(eq["总股本"], errors="coerce")
    eq[float_col] = pd.to_numeric(eq[float_col], errors="coerce")
    eq = eq.dropna(subset=["变更日期", "总股本", float_col])
    if eq.empty:
        return None, "股本结构无有效变更日期与股本数值", None

    eq = eq.sort_values("变更日期").drop_duplicates(subset=["变更日期"], keep="last")
    if start_date is not None:
        eq = eq[eq["变更日期"] >= start_date]
    if end_date is not None:
        eq = eq[eq["变更日期"] <= end_date]
    if eq.empty:
        return None, "当前时间区间内无股本变动记录", None

    eq = eq.assign(
        总股本_亿股=eq["总股本"] / 1e8,
        流通股本_亿股=eq[float_col] / 1e8,
    )
    return eq, None, float_col


def _truncate_label(text: str, max_len: int = 14) -> str:
    t = (text or "").strip()
    if not t or t.lower() == "nan":
        t = "—"
    return t if len(t) <= max_len else t[: max_len - 1] + "…"


def render_chart_equity_capital(
    df_eq: pd.DataFrame, company_name: str, float_source_col: str
) -> None:
    """总股本与流通股本随变更日期的阶梯折线（亿股）；悬停与图上标签展示变动原因。"""
    if "变动原因" in df_eq.columns:
        reason_series = (
            df_eq["变动原因"].fillna("—").astype(str).replace("", "—").replace("nan", "—")
        )
    else:
        reason_series = pd.Series(["—"] * len(df_eq), index=df_eq.index)
    reason_full = reason_series.tolist()
    reason_short = [_truncate_label(str(r)) for r in reason_full]
    customdata = [[r] for r in reason_full]

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=df_eq["变更日期"],
            y=df_eq["总股本_亿股"],
            name="总股本",
            mode="lines+markers+text",
            line={"color": "#2ca02c"},
            line_shape="hv",
            marker={"size": 6},
            text=reason_short,
            textposition="top center",
            textfont={"size": 10},
            customdata=customdata,
            hovertemplate=(
                "%{x|%Y-%m-%d}<br>总股本: %{y:.2f} 亿股"
                "<br>变动原因: %{customdata[0]}<extra></extra>"
            ),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=df_eq["变更日期"],
            y=df_eq["流通股本_亿股"],
            name=f"流通股本（{float_source_col}）",
            mode="lines+markers",
            line={"color": "#9467bd"},
            line_shape="hv",
            marker={"size": 6},
            customdata=customdata,
            hovertemplate=(
                "%{x|%Y-%m-%d}<br>流通股本: %{y:.2f} 亿股"
                "<br>变动原因: %{customdata[0]}<extra></extra>"
            ),
        )
    )
    fig.update_layout(
        height=420,
        margin={"l": 20, "r": 20, "t": 56, "b": 20},
        title=f"{company_name}：总股本与流通股本（变更日，亿股）",
        yaxis={"title": "股本（亿股）", "rangemode": "tozero"},
        xaxis={"title": ""},
        legend={"orientation": "h", "y": 1.06, "x": 0},
    )
    st.plotly_chart(fig, use_container_width=True)


def prepare_ttm_revenue_vs_mcap(
    df_income_prepared: pd.DataFrame, df_mcap_daily: Optional[pd.DataFrame]
) -> Tuple[Optional[pd.DataFrame], Optional[pd.DataFrame], Optional[str]]:
    """
    返回:
        - 季度表：TTM 营收 + 各报告日对齐的总市值（用于校验/备用）；
        - 密序表：当前区间内全部行情日的总市值（用于折线，周 K/日 K 原样密度）；
        - 错误信息。
    """
    if df_mcap_daily is None or df_mcap_daily.empty:
        return (
            None,
            None,
            "未找到 market_data 下的 weekly_hist_with_mcap（或旧版 daily）文件，请先运行 fetch_hist_with_market_cap",
        )
    if "总市值" not in df_mcap_daily.columns:
        return None, None, "日行情表缺少列: 总市值"

    inc = df_income_prepared.copy()
    if "营业总收入_亿元" not in inc.columns:
        return None, None, "TTM 表缺少列: 营业总收入_亿元"
    inc["报告日"] = pd.to_datetime(inc["报告日"], errors="coerce")
    inc = inc.dropna(subset=["报告日"]).sort_values("报告日")
    if inc.empty:
        return None, None, "TTM 数据为空"

    m = df_mcap_daily.copy()
    m["日期"] = pd.to_datetime(m["日期"], errors="coerce")
    m["总市值"] = pd.to_numeric(m["总市值"], errors="coerce")
    m = m.dropna(subset=["日期"]).sort_values("日期")

    merged = pd.merge_asof(
        inc,
        m[["日期", "总市值"]],
        left_on="报告日",
        right_on="日期",
        direction="backward",
    )
    merged["总市值_亿元"] = merged["总市值"] / 1e8
    merged = merged.dropna(subset=["总市值_亿元"])
    if merged.empty:
        return None, None, "合并后无有效总市值（请检查日期区间是否与日行情重叠）"

    t_min = inc["报告日"].min()
    t_max = inc["报告日"].max()
    mcap_line = m[(m["日期"] >= t_min) & (m["日期"] <= t_max)].copy()
    mcap_line["总市值_亿元"] = mcap_line["总市值"] / 1e8
    mcap_line = mcap_line.dropna(subset=["总市值_亿元"])
    if mcap_line.empty:
        mcap_line = None

    return merged, mcap_line, None


def render_chart_ttm_revenue_mcap(
    df_quarterly: pd.DataFrame,
    company_name: str,
    df_mcap_line: Optional[pd.DataFrame] = None,
) -> None:
    """柱状：各报告日 TTM 总营收；折线：区间内全时点总市值（更密），双 Y 轴。"""
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(
        go.Bar(
            x=df_quarterly["报告日"],
            y=df_quarterly["营业总收入_亿元"],
            name="TTM营业总收入",
            marker_color="#1f77b4",
        ),
        secondary_y=False,
    )
    if df_mcap_line is not None and not df_mcap_line.empty:
        line_x = df_mcap_line["日期"]
        line_y = df_mcap_line["总市值_亿元"]
        line_mode = "lines"
    else:
        line_x = df_quarterly["报告日"]
        line_y = df_quarterly["总市值_亿元"]
        line_mode = "lines+markers"
    fig.add_trace(
        go.Scatter(
            x=line_x,
            y=line_y,
            name="总市值",
            mode=line_mode,
            line={"color": "#ff7f0e"},
        ),
        secondary_y=True,
    )
    fig.update_yaxes(title_text="TTM营业总收入（亿元）", secondary_y=False)
    fig.update_yaxes(title_text="总市值（亿元）", secondary_y=True)
    fig.update_layout(
        height=420,
        margin={"l": 20, "r": 20, "t": 40, "b": 20},
        title=f"{company_name}：TTM总营收与总市值",
        legend={"orientation": "h", "y": 1.05, "x": 0},
    )
    st.plotly_chart(fig, use_container_width=True)


def load_company_financial_data(
    data_root: str, company_name: str
) -> Tuple[Optional[pd.DataFrame], Optional[pd.DataFrame], List[str]]:
    paths = get_company_file_paths(data_root, company_name)
    warnings: List[str] = []

    df_income_ttm = _safe_read_csv(paths["income_ttm"])
    df_balance = _safe_read_csv(paths["balance_annual"])

    if df_income_ttm is None:
        warnings.append(f"未找到或无法读取文件: {paths['income_ttm']}")
    if df_balance is None:
        warnings.append(f"未找到或无法读取文件: {paths['balance_annual']}")

    return df_income_ttm, df_balance, warnings


def prepare_income_ttm_with_mom(df_income_ttm: pd.DataFrame) -> Tuple[Optional[pd.DataFrame], Optional[str]]:
    required_cols = ["报告日", "营业总收入"]
    missing_cols = [col for col in required_cols if col not in df_income_ttm.columns]
    if missing_cols:
        return None, f"TTM利润表缺少字段: {', '.join(missing_cols)}"

    df = df_income_ttm.copy()
    df["报告日"] = pd.to_datetime(df["报告日"], errors="coerce")
    df["营业总收入"] = pd.to_numeric(df["营业总收入"], errors="coerce")
    df = df.dropna(subset=["报告日", "营业总收入"]).sort_values("报告日")
    if df.empty:
        return None, "TTM利润表没有可用数据（报告日/营业总收入为空）"

    df["营业总收入_亿元"] = df["营业总收入"] / 1e8
    df["环比增速_pct"] = df["营业总收入"].pct_change(periods=1) * 100
    return df, None


def prepare_price_analysis(df_market: pd.DataFrame) -> Tuple[Optional[pd.DataFrame], Optional[str]]:
    required_cols = ["日期", "收盘价"]
    missing_cols = [col for col in required_cols if col not in df_market.columns]
    if missing_cols:
        return None, f"价格分析缺少字段: {', '.join(missing_cols)}"

    df = df_market.copy()
    df["日期"] = pd.to_datetime(df["日期"], errors="coerce")
    df["收盘价"] = pd.to_numeric(df["收盘价"], errors="coerce")
    if "总历史分位数" in df.columns:
        df["总历史分位数"] = pd.to_numeric(df["总历史分位数"], errors="coerce")

    df = df.dropna(subset=["日期", "收盘价"]).sort_values("日期")
    if df.empty:
        return None, "价格分析数据为空（日期/收盘价无有效值）"
    return df, None


def prepare_inventory_vs_ttm(
    df_balance: pd.DataFrame, df_income_ttm: pd.DataFrame
) -> Tuple[Optional[pd.DataFrame], Optional[str]]:
    required_balance = ["报告日", "存货"]
    required_income = ["报告日", "营业总收入"]
    missing_balance = [col for col in required_balance if col not in df_balance.columns]
    missing_income = [col for col in required_income if col not in df_income_ttm.columns]
    if missing_balance or missing_income:
        missing_text = []
        if missing_balance:
            missing_text.append(f"资产负债表缺少: {', '.join(missing_balance)}")
        if missing_income:
            missing_text.append(f"TTM利润表缺少: {', '.join(missing_income)}")
        return None, "；".join(missing_text)

    b = df_balance.copy()
    i = df_income_ttm.copy()

    b["报告日"] = pd.to_datetime(b["报告日"], errors="coerce")
    i["报告日"] = pd.to_datetime(i["报告日"], errors="coerce")
    b["存货"] = pd.to_numeric(b["存货"], errors="coerce")
    i["营业总收入"] = pd.to_numeric(i["营业总收入"], errors="coerce")
    b = b.dropna(subset=["报告日", "存货"]).sort_values("报告日")
    i = i.dropna(subset=["报告日", "营业总收入"]).sort_values("报告日")

    if b.empty or i.empty:
        return None, "存货或TTM营收数据为空，无法计算存货/TTM营收"

    result_rows = []
    for _, row in b.iterrows():
        report_date = row["报告日"]
        matched = i[i["报告日"] <= report_date]
        if matched.empty:
            continue
        nearest = matched.iloc[-1]
        revenue = nearest["营业总收入"]
        if pd.isna(revenue) or revenue <= 0:
            continue
        inventory = row["存货"]
        result_rows.append(
            {
                "报告日": report_date,
                "存货_亿元": inventory / 1e8,
                "TTM营业总收入_亿元": revenue / 1e8,
                "存货占TTM营收比_pct": (inventory / revenue) * 100,
            }
        )

    result = pd.DataFrame(result_rows).sort_values("报告日")
    if result.empty:
        return None, "没有可用于绘图的存货/TTM匹配数据"
    return result, None


# 资产负债表柱图不展示的小计/合计行（仍可用于分段锚点）
BALANCE_BAR_EXCLUDE_ITEMS = frozenset(
    {
        "流动资产合计",
        "非流动资产合计",
        "资产总计",
        "流动负债合计",
        "负债合计",
        "归属于母公司股东权益合计",
        "所有者权益(或股东权益)合计",
    }
)


def prepare_latest_balance_bar(df_balance: pd.DataFrame) -> Tuple[Optional[pd.DataFrame], Optional[str]]:
    """
    取最新一期资产负债表：按 AkShare 宽表常见锚点列，将「资产总计」之前、
    「流动负债」～「负债合计」、「所有者权益」～「所有者权益(或股东权益)合计」
    范围内所有有数值的科目加入柱图（保持报表列顺序）；小计/合计行见 BALANCE_BAR_EXCLUDE_ITEMS。
    若缺少锚点列则退化为除报告日、轧差总计及排除项外的全部数值列（类别记为「项目」）。
    """
    if "报告日" not in df_balance.columns:
        return None, "资产负债表缺少字段: 报告日"

    df = df_balance.copy()
    df["报告日"] = pd.to_datetime(df["报告日"], errors="coerce")
    df = df.dropna(subset=["报告日"]).sort_values("报告日")
    if df.empty:
        return None, "资产负债表没有有效报告日数据"

    cols = list(df.columns)
    latest = df.iloc[-1]
    rows: List[dict] = []

    def append_cols(col_names: List[str], category: str) -> None:
        for col in col_names:
            if col == "报告日" or col in BALANCE_BAR_EXCLUDE_ITEMS:
                continue
            value = pd.to_numeric(latest[col], errors="coerce")
            if pd.isna(value):
                continue
            rows.append({"项目": col, "金额_亿元": value / 1e8, "类别": category})

    asset_cols: List[str] = []
    liability_cols: List[str] = []
    equity_cols: List[str] = []

    try:
        i_end_asset = cols.index("资产总计")
        asset_cols = cols[1 : i_end_asset + 1]
    except ValueError:
        pass

    try:
        i_l0 = cols.index("流动负债")
        i_l1 = cols.index("负债合计")
        liability_cols = cols[i_l0 : i_l1 + 1]
    except ValueError:
        pass

    try:
        i_e0 = cols.index("所有者权益")
        i_e1 = cols.index("所有者权益(或股东权益)合计")
        equity_cols = cols[i_e0 : i_e1 + 1]
    except ValueError:
        pass

    if asset_cols or liability_cols or equity_cols:
        append_cols(asset_cols, "资产")
        append_cols(liability_cols, "负债")
        append_cols(equity_cols, "权益")
    else:
        skip = {
            "报告日",
            "负债和所有者权益(或股东权益)总计",
        } | set(BALANCE_BAR_EXCLUDE_ITEMS)
        for col in cols:
            if col in skip:
                continue
            value = pd.to_numeric(latest[col], errors="coerce")
            if pd.isna(value):
                continue
            rows.append({"项目": col, "金额_亿元": value / 1e8, "类别": "项目"})

    bar_df = pd.DataFrame(rows)
    if bar_df.empty:
        return None, "最新资产负债表无有效数值科目（或缺少资产/负债分段锚点列）"

    bar_df["绘图值_亿元"] = bar_df["金额_亿元"]
    return bar_df, None


def render_chart_income_mom(df: pd.DataFrame) -> None:
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(
        go.Scatter(
            x=df["报告日"],
            y=df["营业总收入_亿元"],
            name="TTM营业总收入",
            mode="lines+markers",
        ),
        secondary_y=False,
    )
    fig.add_trace(
        go.Scatter(
            x=df["报告日"],
            y=df["环比增速_pct"],
            name="环比增速",
            mode="lines+markers",
            line={"dash": "dash"},
        ),
        secondary_y=True,
    )
    fig.update_yaxes(title_text="营收（亿元）", secondary_y=False)
    fig.update_yaxes(title_text="环比（%）", secondary_y=True)
    fig.update_layout(height=420, margin={"l": 20, "r": 20, "t": 40, "b": 20})
    fig.update_layout(title="图1：TTM营业总收入与环比增速")
    st.plotly_chart(fig, use_container_width=True)


def render_chart_price_analysis(df: pd.DataFrame) -> None:
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(
        go.Scatter(
            x=df["日期"],
            y=df["收盘价"],
            name="收盘价",
            mode="lines",
            line={"color": "#1f77b4"},
        ),
        secondary_y=False,
    )

    if "总历史分位数" in df.columns:
        fig.add_trace(
            go.Scatter(
                x=df["日期"],
                y=df["总历史分位数"] * 100,
                name="总历史分位数",
                mode="lines",
                line={"dash": "dash", "color": "#9467bd"},
            ),
            secondary_y=True,
        )
        fig.update_yaxes(title_text="分位数（%）", secondary_y=True)

    fig.update_yaxes(title_text="收盘价", secondary_y=False)
    fig.update_layout(
        height=380,
        margin={"l": 20, "r": 20, "t": 40, "b": 20},
        title="图0：A股价格与历史分位数",
    )
    st.plotly_chart(fig, use_container_width=True)


def render_chart_inventory_ttm(df: pd.DataFrame) -> None:
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(
        go.Bar(
            x=df["报告日"],
            y=df["存货_亿元"],
            name="存货",
        ),
        secondary_y=False,
    )
    fig.add_trace(
        go.Scatter(
            x=df["报告日"],
            y=df["存货占TTM营收比_pct"],
            name="存货/TTM营收",
            mode="lines+markers",
        ),
        secondary_y=True,
    )
    fig.update_yaxes(title_text="存货（亿元）", secondary_y=False)
    fig.update_yaxes(title_text="占比（%）", secondary_y=True)
    fig.update_layout(height=420, margin={"l": 20, "r": 20, "t": 40, "b": 20})
    fig.update_layout(title="图2：存货规模与存货/TTM营收")
    st.plotly_chart(fig, use_container_width=True)


def render_chart_latest_balance(bar_df: pd.DataFrame, latest_report_date: pd.Timestamp) -> None:
    assets = bar_df[bar_df["类别"] == "资产"]
    liabilities = bar_df[bar_df["类别"] == "负债"]
    equity = bar_df[bar_df["类别"] == "权益"]
    other = bar_df[bar_df["类别"] == "项目"]

    fig = go.Figure()
    if not assets.empty:
        fig.add_trace(
            go.Bar(
                x=assets["项目"],
                y=assets["绘图值_亿元"],
                name="资产",
                marker_color="#2ca02c",
                hovertemplate="项目: %{x}<br>资产: %{y:.2f} 亿元<extra></extra>",
            )
        )
    if not liabilities.empty:
        fig.add_trace(
            go.Bar(
                x=liabilities["项目"],
                y=liabilities["绘图值_亿元"],
                name="负债",
                marker_color="#d62728",
                hovertemplate="项目: %{x}<br>负债: %{y:.2f} 亿元<extra></extra>",
            )
        )
    if not equity.empty:
        fig.add_trace(
            go.Bar(
                x=equity["项目"],
                y=equity["绘图值_亿元"],
                name="所有者权益",
                marker_color="#1f77b4",
                hovertemplate="项目: %{x}<br>权益: %{y:.2f} 亿元<extra></extra>",
            )
        )
    if not other.empty:
        fig.add_trace(
            go.Bar(
                x=other["项目"],
                y=other["绘图值_亿元"],
                name="项目",
                marker_color="#7f7f7f",
                hovertemplate="项目: %{x}<br>金额: %{y:.2f} 亿元<extra></extra>",
            )
        )

    n_bars = len(bar_df)
    plot_height = min(2400, max(480, 380 + n_bars * 10))
    bottom_margin = min(320, max(120, 40 + int(n_bars * 0.25)))
    x_order = bar_df["项目"].tolist()

    fig.update_layout(
        height=plot_height,
        margin={"l": 20, "r": 20, "t": 50, "b": bottom_margin},
        xaxis={
            "tickangle": -55,
            "title": "",
            "categoryorder": "array",
            "categoryarray": x_order,
        },
        yaxis={"title": "金额（亿元）", "rangemode": "tozero"},
        barmode="group",
        title=f"图3：最新资产负债表全部科目（{latest_report_date.strftime('%Y-%m-%d')}）",
        legend={"orientation": "h", "y": 1.02, "x": 0},
    )
    st.plotly_chart(fig, use_container_width=True)


def render_section_header(title: str, subtitle: str) -> None:
    st.markdown(f"## {title}")
    st.caption(subtitle)


def render_pretty_divider() -> None:
    st.markdown(
        """
<div style="margin: 10px 0 18px 0;">
  <hr style="height: 1px; border: 0; background: linear-gradient(90deg, rgba(0,0,0,0), rgba(120,120,120,0.6), rgba(0,0,0,0));" />
</div>
""",
        unsafe_allow_html=True,
    )


def main() -> None:
    st.set_page_config(page_title="财务分析看板", layout="wide")
    st.title("财务分析看板（Streamlit MVP）")
    st.caption("运行命令: streamlit run streamlit_app.py")

    data_root = get_data_root()
    try:
        os.makedirs(data_root, exist_ok=True)
    except OSError as e:
        st.sidebar.error(f"无法创建数据目录: {e}")

    st.sidebar.header("配置")
    st.sidebar.text(f"DATA_ROOT: {data_root}")

    st.sidebar.subheader("拉取 / 更新数据")
    fetch_input = st.sidebar.text_input(
        "公司名或代码",
        placeholder="例如：福耀玻璃 或 sh600660",
        help="需联网。先拉财务三表与 TTM，再拉周 K 与总市值；行情失败时不影响其余图。",
    )
    if st.sidebar.button("拉取数据", type="primary", use_container_width=True):
        code, name, ferr = resolve_user_fetch_input(fetch_input)
        if ferr:
            st.error(ferr)
        else:
            out_dir = build_company_output_dir(name, base_dir=data_root)
            with st.status(f"正在拉取：{name}（{code}）", expanded=True) as status:
                status.write("正在下载财务报表并生成 TTM …")
                try:
                    result = fetch_company_financial_data(code, name, output_dir=out_dir)
                except Exception as e:
                    result = None
                    fin_exc: Optional[Exception] = e
                else:
                    fin_exc = None
                if fin_exc is not None:
                    status.update(label="财务拉取异常", state="error")
                    st.error(f"财务拉取异常: {fin_exc}")
                elif result is None:
                    status.update(label="财务拉取失败", state="error")
                    st.error("财务数据拉取失败（可能网络或接口错误），请查看终端日志")
                elif not company_financial_files_ready(data_root, name):
                    status.update(label="落盘不完整", state="error")
                    st.error("财务文件未完整写入（缺少 TTM 利润表或资产负债表），请检查终端日志")
                else:
                    status.write("财务数据已就绪。正在拉取周 K 行情与总市值 …")
                    m_err: Optional[str] = None
                    try:
                        _, m_err = fetch_hist_with_market_cap(
                            code, name, data_root=data_root, save_csv=True
                        )
                    except Exception as e:
                        m_err = str(e)
                    if m_err:
                        status.write(f"行情未成功: {m_err}")
                        st.warning(f"行情/总市值未拉取成功，第一块可能无市值折线: {m_err}")
                    else:
                        status.write("周 K 行情与总市值已保存")
                    status.write("正在保存股本结构变动表 …")
                    _, eq_save_err = fetch_and_save_equity_structure(
                        code, name, data_root=data_root
                    )
                    if eq_save_err:
                        status.write(f"股本结构表未保存: {eq_save_err}")
                    else:
                        status.write("股本结构表已保存（供总股本/流通股本图）")
                    st.session_state.company_select = name
                    status.update(label="完成", state="complete")
                    st.rerun()

    companies = sorted(list_companies(data_root))
    if not companies:
        st.warning(
            f"当前数据目录下尚无公司子目录: {data_root}\n\n"
            "请在侧栏输入公司名或代码后点击「拉取数据」（需联网）。"
        )
        st.info("也可通过环境变量 DATA_ROOT 指定数据根路径，例如: DATA_ROOT=./data/companies")
        st.stop()

    if (
        "company_select" not in st.session_state
        or st.session_state.company_select not in companies
    ):
        st.session_state.company_select = companies[0]

    selected_company = st.sidebar.selectbox("选择公司", companies, key="company_select")
    if (
        company_financial_files_ready(data_root, selected_company)
        and not company_market_hist_ready(data_root, selected_company)
    ):
        st.sidebar.caption("该公司尚无行情 CSV，第一块市值折线可能缺失；可重新点击「拉取数据」尝试补全。")
    df_income_ttm, df_balance, warnings = load_company_financial_data(data_root, selected_company)
    df_mcap_daily = load_hist_with_mcap(data_root, selected_company)
    df_equity_gbjg = load_equity_structure_gbjg(data_root, selected_company)

    for w in warnings:
        st.warning(w)

    if df_income_ttm is None or df_balance is None:
        st.stop()

    income_prepared, income_err = prepare_income_ttm_with_mom(df_income_ttm)
    inventory_prepared, inventory_err = prepare_inventory_vs_ttm(df_balance, df_income_ttm)
    balance_bar, balance_err = prepare_latest_balance_bar(df_balance)

    chart_start: Optional[pd.Timestamp] = None
    chart_end: Optional[pd.Timestamp] = None
    if income_prepared is not None and len(income_prepared) > 1:
        min_date = income_prepared["报告日"].min().date()
        max_date = income_prepared["报告日"].max().date()
        date_range = st.sidebar.slider(
            "时间区间（第一至三块）",
            min_value=min_date,
            max_value=max_date,
            value=(min_date, max_date),
        )
        chart_start = pd.to_datetime(date_range[0])
        chart_end = pd.to_datetime(date_range[1])
        income_prepared = income_prepared[
            (income_prepared["报告日"] >= chart_start)
            & (income_prepared["报告日"] <= chart_end)
        ]
        if inventory_prepared is not None:
            inventory_prepared = inventory_prepared[
                (inventory_prepared["报告日"] >= chart_start)
                & (inventory_prepared["报告日"] <= chart_end)
            ]

    render_section_header(
        "第一块：价格分析",
        "TTM 总营收（柱，按报告期）；总市值（折线）；总股本与流通股本（股本变动表，与侧栏时间区间一致）",
    )
    if income_err:
        st.warning(income_err)
    elif income_prepared is None or income_prepared.empty:
        st.warning("第一块暂无可展示数据（请检查时间区间或 TTM 数据）")
    else:
        merged_rm, mcap_line, merge_err = prepare_ttm_revenue_vs_mcap(
            income_prepared, df_mcap_daily
        )
        if merge_err:
            st.warning(merge_err)
        elif merged_rm is not None and not merged_rm.empty:
            render_chart_ttm_revenue_mcap(merged_rm, selected_company, mcap_line)
        else:
            st.info("第一块暂无图表（合并后无有效数据）")

    st.markdown("**总股本与流通股本**")
    st.caption("数据来自 `market_data/*_equity_structure_gbjg_em.csv`（阶梯折线为变更生效口径；流通口径以图例列名为准）")
    eq_prepared, eq_err, float_src_col = prepare_equity_capital_chart_df(
        df_equity_gbjg, chart_start, chart_end
    )
    if eq_err:
        st.warning(eq_err)
    elif eq_prepared is not None and float_src_col is not None:
        render_chart_equity_capital(eq_prepared, selected_company, float_src_col)

    render_pretty_divider()

    render_section_header("第二块：利润表趋势", "展示 TTM 营收规模和环比变化趋势")
    if income_err:
        st.warning(income_err)
    elif income_prepared is None or income_prepared.empty:
        st.warning("第二块暂无可展示数据")
    else:
        render_chart_income_mom(income_prepared)

    render_pretty_divider()

    render_section_header("第三块：存货压力", "展示存货规模及其相对营收压力")
    if inventory_err:
        st.warning(inventory_err)
    elif inventory_prepared is None or inventory_prepared.empty:
        st.warning("第三块暂无可展示数据")
    else:
        render_chart_inventory_ttm(inventory_prepared)

    render_pretty_divider()

    render_section_header(
        "第四块：资产负债结构",
        "展示最新一期资产负债表全部科目（资产 / 负债 / 所有者权益分段，与源表列顺序一致）",
    )
    if balance_err:
        st.warning(balance_err)
    elif balance_bar is None or balance_bar.empty:
        st.warning("第四块暂无可展示数据")
    else:
        latest_report_date = pd.to_datetime(df_balance["报告日"], errors="coerce").dropna().max()
        render_chart_latest_balance(balance_bar, latest_report_date)


if __name__ == "__main__":
    main()
