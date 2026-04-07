#!/usr/bin/env python3
"""个股市场数据：股本结构 stock_zh_a_gbjg_em、历史行情 stock_zh_a_daily 与总市值估算。"""

import os
from datetime import date
from typing import Optional, Tuple

import akshare as ak
import pandas as pd

DEFAULT_DATA_ROOT_DIR = os.path.join("data", "companies")


def _six_digit_code(stock_code: str) -> str:
    """从 sh600660 / 600660.SH / 600660 解析出六位数字代码。"""
    c = stock_code.strip()
    up = c.upper()
    if up.endswith((".SH", ".SZ", ".BJ")):
        left, _ = c.rsplit(".", 1)
        digits = "".join(ch for ch in left if ch.isdigit())
        if len(digits) >= 6:
            return digits[-6:].zfill(6)
        if digits:
            return digits.zfill(6)[-6:]
        raise ValueError(f"无法从代码中解析六位数字: {stock_code!r}")

    low = c.lower()
    if low.startswith(("sh", "sz", "bj")) and len(low) >= 8:
        return low[2:8]

    if c.isdigit() and 1 <= len(c) <= 6:
        return c.zfill(6)

    raise ValueError(
        f"无法解析股票代码: {stock_code!r}，请使用 sh600660、600660 或 600660.SH 等形式"
    )


def to_hist_symbol(stock_code: str) -> str:
    """六位数字代码，如 600660（兼容旧命名）。"""
    return _six_digit_code(stock_code)


def to_daily_api_symbol(stock_code: str) -> str:
    """AkShare stock_zh_a_daily 使用 sh600660 / sz000001 / bjxxxxxx 形式。"""
    six = _six_digit_code(stock_code)
    if six.startswith("6"):
        return f"sh{six}"
    if six.startswith(("0", "3")):
        return f"sz{six}"
    if six.startswith(("8", "4")):
        return f"bj{six}"
    return f"sh{six}"


_DAILY_TO_CN = {
    "date": "日期",
    "open": "开盘",
    "high": "最高",
    "low": "最低",
    "close": "收盘",
    "volume": "成交量",
    "amount": "成交额",
    "outstanding_share": "流通股本",
    "turnover": "换手率",
}


def _rename_daily_columns(df: pd.DataFrame) -> pd.DataFrame:
    out = df.rename(columns={k: v for k, v in _DAILY_TO_CN.items() if k in df.columns})
    if "日期" not in out.columns:
        raise ValueError("行情表缺少日期列（期望 date 或 日期）")
    if "收盘" not in out.columns:
        raise ValueError("行情表缺少收盘价列（期望 close 或 收盘）")
    out = out.copy()
    out["日期"] = pd.to_datetime(out["日期"], errors="coerce")
    return out


def _resample_ohlc(df: pd.DataFrame, rule: str) -> pd.DataFrame:
    """将日频 OHLC 重采样为周/月（rule 如 W-FRI、ME）。"""
    d = df.copy()
    d["日期"] = pd.to_datetime(d["日期"], errors="coerce")
    d = d.dropna(subset=["日期"]).sort_values("日期")
    d = d.set_index("日期")
    agg: dict = {}
    if "开盘" in d.columns:
        agg["开盘"] = "first"
    if "最高" in d.columns:
        agg["最高"] = "max"
    if "最低" in d.columns:
        agg["最低"] = "min"
    if "收盘" in d.columns:
        agg["收盘"] = "last"
    if "成交量" in d.columns:
        agg["成交量"] = "sum"
    if "成交额" in d.columns:
        agg["成交额"] = "sum"
    if not agg:
        return df
    out = d.resample(rule).agg(agg)
    out = out.dropna(subset=["收盘"], how="all")
    return out.reset_index()


def _gbjg_suffix_for_six(six: str) -> str:
    """纯六位码时推断交易所后缀（gbjg 接口）。"""
    if six.startswith("6"):
        return "SH"
    if six.startswith(("0", "3")):
        return "SZ"
    if six.startswith(("8", "4")):
        return "BJ"
    return "SH"


def to_gbjg_em_symbol(stock_code: str) -> str:
    """
    将 sh600660 / sz000001 转为 AkShare stock_zh_a_gbjg_em 所需格式：600660.SH、000001.SZ。
    若已是 xxx.SH / xxx.SZ / xxx.BJ 形式则规范为大写后缀。
    若为纯六位数字，则按首位规则补后缀。
    """
    c = stock_code.strip()
    up = c.upper()
    if up.endswith((".SH", ".SZ", ".BJ")):
        left, suf = c.rsplit(".", 1)
        six = "".join(ch for ch in left if ch.isdigit())
        if len(six) >= 6:
            six = six[-6:].zfill(6)
        elif six:
            six = six.zfill(6)[-6:]
        else:
            raise ValueError(f"无法解析股票代码: {stock_code!r}")
        return f"{six}.{suf.upper()}"

    low = c.lower()
    if low.startswith("sh") and len(low) >= 8:
        return f"{low[2:8]}.SH"
    if low.startswith("sz") and len(low) >= 8:
        return f"{low[2:8]}.SZ"
    if low.startswith("bj") and len(low) >= 8:
        return f"{low[2:8]}.BJ"

    if c.isdigit() and 1 <= len(c) <= 6:
        six = c.zfill(6)
        return f"{six}.{_gbjg_suffix_for_six(six)}"

    raise ValueError(f"无法解析股票代码: {stock_code!r}，请使用 sh600660 或 600660.SH 等形式")


def fetch_equity_structure_gbjg_em(stock_code: str) -> Tuple[Optional[pd.DataFrame], Optional[str]]:
    """
    调用 ak.stock_zh_a_gbjg_em 获取 A 股股本结构变动表。

    返回:
        (DataFrame, None) 成功；(None, 错误信息) 失败。
    """
    try:
        sym = to_gbjg_em_symbol(stock_code)
    except ValueError as e:
        return None, str(e)

    try:
        df = ak.stock_zh_a_gbjg_em(symbol=sym)
        if df is None or df.empty:
            return None, f"接口返回空数据: symbol={sym}"
        return df, None
    except Exception as e:
        return None, f"stock_zh_a_gbjg_em 调用失败 ({sym}): {e}"


def _normalize_hist_date_param(s: str) -> str:
    """转为 YYYYMMDD。"""
    digits = "".join(ch for ch in s if ch.isdigit())
    if len(digits) >= 8:
        return digits[:8]
    raise ValueError(f"日期格式无效: {s!r}，请使用 YYYYMMDD 或 YYYY-MM-DD")


def fetch_stock_zh_a_daily(
    stock_code: str,
    start_date: str,
    end_date: str,
    period: str = "weekly",
    adjust: str = "",
) -> Tuple[Optional[pd.DataFrame], Optional[str]]:
    """
    调用 ak.stock_zh_a_daily 获取 A 股日行情，再按 period 聚合为周/月。

    period: daily 为日 K；weekly 为周 K（对日频重采样）；monthly 为月 K。

    返回:
        (DataFrame, None) 成功；(None, 错误信息) 失败。
    """
    try:
        sym = to_daily_api_symbol(stock_code)
    except ValueError as e:
        return None, str(e)

    try:
        sd = _normalize_hist_date_param(start_date)
        ed = _normalize_hist_date_param(end_date)
    except ValueError as e:
        return None, str(e)

    try:
        df = ak.stock_zh_a_daily(
            symbol=sym,
            start_date=sd,
            end_date=ed,
            adjust=adjust,
        )
        if df is None or df.empty:
            print(
                "stock_zh_a_daily 返回空数据，入参:",
                f"stock_code={stock_code!r}, symbol={sym!r}, "
                f"start_date={start_date!r} -> {sd!r}, end_date={end_date!r} -> {ed!r}, "
                f"period={period!r}, adjust={adjust!r}",
                flush=True,
            )
            return None, f"stock_zh_a_daily 返回空数据: symbol={sym}"

        df = _rename_daily_columns(df)
        df = df.dropna(subset=["日期"]).sort_values("日期")

        if period == "daily":
            pass
        elif period == "weekly":
            df = _resample_ohlc(df, "W-FRI")
        elif period == "monthly":
            df = _resample_ohlc(df, "M")
        else:
            return None, f"不支持的 period: {period!r}（请用 daily / weekly / monthly）"

        if df.empty:
            return None, f"stock_zh_a_daily 聚合后无数据: symbol={sym}, period={period}"

        return df, None
    except Exception as e:
        print(
            "stock_zh_a_daily 调用失败，入参:",
            f"stock_code={stock_code!r}, symbol={sym!r}, "
            f"start_date={start_date!r} -> {sd!r}, end_date={end_date!r} -> {ed!r}, "
            f"period={period!r}, adjust={adjust!r}",
            flush=True,
        )
        return None, f"stock_zh_a_daily 调用失败 ({sym}): {e}"


def fetch_stock_zh_a_hist(
    stock_code: str,
    start_date: str,
    end_date: str,
    period: str = "weekly",
    adjust: str = "",
) -> Tuple[Optional[pd.DataFrame], Optional[str]]:
    """兼容旧名：等价于 fetch_stock_zh_a_daily（底层已改用 stock_zh_a_daily）。"""
    return fetch_stock_zh_a_daily(
        stock_code, start_date, end_date, period=period, adjust=adjust
    )


def attach_total_market_cap(df_hist: pd.DataFrame, df_equity: pd.DataFrame) -> pd.DataFrame:
    """
    用股本结构表中的「总股本」与收盘价按日期向后对齐，计算总市值（元）= 收盘 × 总股本。

    行情日期早于最早一条股本记录时，总股本、总市值为 NaN。
    """
    if "收盘" not in df_hist.columns:
        raise ValueError("行情表缺少列: 收盘")
    if "变更日期" not in df_equity.columns or "总股本" not in df_equity.columns:
        raise ValueError("股本表缺少列: 变更日期、总股本")

    h = df_hist.copy()
    h["日期"] = pd.to_datetime(h["日期"], errors="coerce")
    h = h.dropna(subset=["日期"]).sort_values("日期")

    eq = df_equity[["变更日期", "总股本"]].copy()
    eq["变更日期"] = pd.to_datetime(eq["变更日期"], errors="coerce")
    eq["总股本"] = pd.to_numeric(eq["总股本"], errors="coerce")
    eq = eq.dropna(subset=["变更日期"]).sort_values("变更日期")
    eq = eq.drop_duplicates(subset=["变更日期"], keep="last")

    merged = pd.merge_asof(
        h,
        eq,
        left_on="日期",
        right_on="变更日期",
        direction="backward",
    )
    close = pd.to_numeric(merged["收盘"], errors="coerce")
    shares = merged["总股本"]
    merged["总市值"] = close * shares
    return merged


def _today_yyyymmdd() -> str:
    return date.today().strftime("%Y%m%d")


def fetch_hist_with_market_cap(
    stock_code_or_name: str,
    company_name: Optional[str] = None,
    start_date: str = "20000101",
    end_date: Optional[str] = None,
    period: str = "weekly",
    adjust: str = "",
    output_dir: Optional[str] = None,
    data_root: str = DEFAULT_DATA_ROOT_DIR,
    save_csv: bool = True,
) -> Tuple[Optional[pd.DataFrame], Optional[str]]:
    """
    拉取历史行情 + 股本结构，合并计算总市值，可选写入 market_data。

    行情来自 ak.stock_zh_a_daily（日频），再按 period 聚合成周/月；默认 2000-01-01 至今天，period=weekly。

    默认保存（period=weekly 时）:
        <data_root>/<公司名>/market_data/<公司名>_weekly_hist_with_mcap.csv
    period=daily 时为:
        <data_root>/<公司名>/market_data/<公司名>_daily_hist_with_mcap.csv
    """
    from fetch_company_financial_data import (
        build_company_output_dir,
        resolve_stock_code_and_company_name,
    )

    stock_code, resolved_name = resolve_stock_code_and_company_name(
        stock_code_or_name, company_name
    )
    if stock_code is None:
        return None, "无法解析股票代码与公司名"

    ed = end_date if end_date is not None else _today_yyyymmdd()
    df_hist, err_h = fetch_stock_zh_a_daily(
        stock_code,
        start_date=start_date,
        end_date=ed,
        period=period,
        adjust=adjust,
    )
    if err_h:
        print(err_h)
        return None, err_h

    df_eq, err_e = fetch_equity_structure_gbjg_em(stock_code)
    if err_e:
        print(err_e)
        return None, err_e

    try:
        df = attach_total_market_cap(df_hist, df_eq)
    except Exception as e:
        return None, f"合并市值失败: {e}"

    if output_dir is None:
        output_dir = build_company_output_dir(resolved_name, base_dir=data_root)

    if save_csv:
        market_dir = os.path.join(output_dir, "market_data")
        os.makedirs(market_dir, exist_ok=True)
        suffix = "weekly" if period == "weekly" else period
        out_path = os.path.join(
            market_dir, f"{resolved_name}_{suffix}_hist_with_mcap.csv"
        )
        df.to_csv(out_path, index=False, encoding="utf-8-sig")
        label = "周K" if period == "weekly" else period
        print(
            f"历史行情({label},含总市值)已保存: {os.path.abspath(out_path)}  行数={len(df)}"
        )

    return df, None


def fetch_and_save_equity_structure(
    stock_code_or_name: str,
    company_name: Optional[str] = None,
    output_dir: Optional[str] = None,
    data_root: str = DEFAULT_DATA_ROOT_DIR,
) -> Tuple[Optional[pd.DataFrame], Optional[str]]:
    """
    解析公司名与代码，拉取股本结构并保存为 CSV。

    规则与 fetch_company_financial_data 一致：company_name 为 None 时，第一个参数为公司名。
    默认保存: <data_root>/<公司名>/market_data/<公司名>_equity_structure_gbjg_em.csv
    """
    from fetch_company_financial_data import (
        build_company_output_dir,
        resolve_stock_code_and_company_name,
    )

    stock_code, resolved_name = resolve_stock_code_and_company_name(
        stock_code_or_name, company_name
    )
    if stock_code is None:
        return None, "无法解析股票代码与公司名"

    if output_dir is None:
        output_dir = build_company_output_dir(resolved_name, base_dir=data_root)

    market_dir = os.path.join(output_dir, "market_data")
    os.makedirs(market_dir, exist_ok=True)

    df, err = fetch_equity_structure_gbjg_em(stock_code)
    if err:
        print(err)
        return None, err

    out_path = os.path.join(
        market_dir, f"{resolved_name}_equity_structure_gbjg_em.csv"
    )
    df.to_csv(out_path, index=False, encoding="utf-8-sig")
    print(f"股本结构已保存: {os.path.abspath(out_path)}  行数={len(df)}")
    return df, None


if __name__ == "__main__":
    # 示例：股本结构
    fetch_and_save_equity_structure("sh600660", "福耀玻璃")
    # 历史行情 + 总市值（stock_zh_a_daily → 周 K，2000 年至今，收盘价 × 总股本）
    fetch_hist_with_market_cap("sh600660", "福耀玻璃")
