#!/usr/bin/env python3
# 完整的财务分析流程：从获取年度报表到计算TTM数据

import akshare as ak
import pandas as pd
import os
from contextlib import contextmanager

# 需要删除的列
COLUMNS_TO_REMOVE = ["数据源", "是否审计", "公告日期", "币种", "类型", "更新日期"]
DEFAULT_DATA_ROOT_DIR = os.path.join("data", "companies")
PROXY_ENV_KEYS = [
    "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY",
    "http_proxy", "https_proxy", "all_proxy",
]


def build_company_output_dir(company_name, base_dir=DEFAULT_DATA_ROOT_DIR):
    """构建公司数据输出目录: <base_dir>/<公司名>"""
    return os.path.join(base_dir, company_name)


def resolve_stock_code_and_company_name(stock_code_or_name, company_name=None):
    """
    统一解析股票代码和公司名称。

    用法:
        - 仅公司名: company_name 为 None 时，将第一个参数视为公司简称/全称，通过
          stock_code_mapper.find_stock_code_by_name 解析；底层使用 AkShare
          stock_info_a_code_name() 拉取 A 股列表后做精确匹配，失败则模糊匹配。
        - 显式代码: 传入 (stock_code, company_name)，第一个参数为带交易所前缀的代码
          （如 sh600660），不再查表。

    返回:
        (stock_code, company_name) 或解析失败时 (None, None)。
    """
    from stock_code_mapper import find_stock_code_by_name as infer_stock_code

    if company_name is None:
        company_name = stock_code_or_name
        stock_code = infer_stock_code(company_name)
        if stock_code is None:
            print(f"错误: 无法从公司名称 '{company_name}' 推断股票代码")
            print("请直接提供股票代码（如'sh600660'）")
            return None, None
    else:
        stock_code = stock_code_or_name

    return stock_code, company_name


def has_local_financial_data(company_name, output_dir):
    """检查绘图所需的关键本地数据是否存在"""
    required_files = [
        os.path.join(output_dir, "TTM_data", f"{company_name}_income_statement_TTM.csv"),
        os.path.join(output_dir, "annual_reports", f"{company_name}_income_statement.csv"),
    ]
    return all(os.path.exists(path) for path in required_files)


@contextmanager
def temporary_disable_proxy_env():
    """临时移除代理环境变量，退出时恢复"""
    backup = {key: os.environ.get(key) for key in PROXY_ENV_KEYS}
    try:
        for key in PROXY_ENV_KEYS:
            os.environ.pop(key, None)
        yield
    finally:
        for key, value in backup.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


def fetch_financial_report_with_proxy_fallback(stock_code, symbol):
    """获取财报数据，遇到代理隧道错误时自动禁用代理重试一次"""
    try:
        return ak.stock_financial_report_sina(stock=stock_code, symbol=symbol)
    except Exception as first_error:
        error_text = str(first_error)
        # 仅在疑似代理错误时做一次无代理重试
        if "ProxyError" not in error_text and "Tunnel connection failed" not in error_text:
            raise

        print(f"检测到代理错误，尝试禁用代理后重试: {symbol}")
        with temporary_disable_proxy_env():
            return ak.stock_financial_report_sina(stock=stock_code, symbol=symbol)

def fetch_and_clean_balance_sheet(stock_code, company_name):
    """获取并清洗资产负债表"""
    print(f"获取 {company_name} 的资产负债表...")
    
    try:
        # 调用API获取资产负债表
        df = fetch_financial_report_with_proxy_fallback(stock_code, "资产负债表")
        print(f"API调用成功！返回数据形状: {df.shape}")
        
        # 删除指定的列
        for col in COLUMNS_TO_REMOVE:
            if col in df.columns:
                df = df.drop(columns=[col])
        
        # 将报告日转换为datetime格式
        df['报告日'] = pd.to_datetime(df['报告日'], format='%Y%m%d')
        
        # 按日期排序
        df = df.sort_values('报告日')
        
        return df
        
    except Exception as e:
        print(f"获取资产负债表失败: {e}")
        import traceback
        traceback.print_exc()
        return None

def fetch_and_clean_income_statement(stock_code, company_name):
    """获取并清洗利润表"""
    print(f"获取 {company_name} 的利润表...")
    
    try:
        # 调用API获取利润表
        df = fetch_financial_report_with_proxy_fallback(stock_code, "利润表")
        print(f"API调用成功！返回数据形状: {df.shape}")
        
        # 删除指定的列
        for col in COLUMNS_TO_REMOVE:
            if col in df.columns:
                df = df.drop(columns=[col])
        
        # 将报告日转换为datetime格式
        df['报告日'] = pd.to_datetime(df['报告日'], format='%Y%m%d')
        
        # 按日期排序
        df = df.sort_values('报告日')
        
        return df
        
    except Exception as e:
        print(f"获取利润表失败: {e}")
        import traceback
        traceback.print_exc()
        return None

def fetch_and_clean_cash_flow(stock_code, company_name):
    """获取并清洗现金流量表"""
    print(f"获取 {company_name} 的现金流量表...")
    
    try:
        # 调用API获取现金流量表
        df = fetch_financial_report_with_proxy_fallback(stock_code, "现金流量表")
        print(f"API调用成功！返回数据形状: {df.shape}")
        
        # 删除指定的列
        for col in COLUMNS_TO_REMOVE:
            if col in df.columns:
                df = df.drop(columns=[col])
        
        # 将报告日转换为datetime格式
        df['报告日'] = pd.to_datetime(df['报告日'], format='%Y%m%d')
        
        # 按日期排序
        df = df.sort_values('报告日')
        
        return df
        
    except Exception as e:
        print(f"获取现金流量表失败: {e}")
        import traceback
        traceback.print_exc()
        return None

def save_to_disk(df, company_name, report_type, output_dir):
    """将DataFrame保存到磁盘"""
    if df is None:
        print(f"警告：{report_type} 数据为空，跳过保存")
        return False
    
    # 创建输出目录
    os.makedirs(output_dir, exist_ok=True)
    
    # 构建文件名
    filename = f"{company_name}_{report_type}.csv"
    filepath = os.path.join(output_dir, filename)
    
    # 保存为CSV文件
    df.to_csv(filepath, index=False, encoding='utf-8-sig')
    
    print(f"{report_type} 已保存到 {filepath}")
    print(f"数据条数: {len(df)}")
    return True

def parse_quarter_from_date(date_obj):
    """从日期对象解析季度"""
    month = date_obj.month
    if month == 3:
        return 1, "Q1"
    elif month == 6:
        return 2, "Q2"
    elif month == 9:
        return 3, "Q3"
    elif month == 12:
        return 4, "Q4"
    else:
        return None, None

def find_first_complete_year(df):
    """找到第一个包含完整4个季度数据的年份"""
    # 按日期排序
    df = df.sort_values('报告日')
    
    # 确保报告日是datetime格式
    if df['报告日'].dtype != 'datetime64[ns]':
        df['报告日'] = pd.to_datetime(df['报告日'])
    
    # 添加年份和季度信息
    df['year'] = df['报告日'].dt.year
    df['quarter'] = df['报告日'].apply(lambda x: parse_quarter_from_date(x)[0])
    
    # 过滤掉非季度数据
    df_quarter = df[df['quarter'].notna()].copy()
    
    # 统计每个年份的季度数量
    year_quarter_count = df_quarter.groupby('year')['quarter'].nunique()
    
    # 找到第一个包含4个季度的年份
    complete_years = year_quarter_count[year_quarter_count == 4].index.tolist()
    
    if complete_years:
        first_complete_year = min(complete_years)
        print(f"找到第一个包含完整4个季度数据的年份: {first_complete_year}")
        return first_complete_year, df_quarter
    else:
        print("警告：没有找到包含完整4个季度数据的年份")
        return None, df_quarter

def extract_quarterly_data(df, report_type):
    """提取季度数据"""
    print(f"\n处理 {report_type}...")
    print(f"原始数据形状: {df.shape}")
    
    # 按日期排序
    df = df.sort_values('报告日')
    
    # 确保报告日是datetime格式
    if df['报告日'].dtype != 'datetime64[ns]':
        df['报告日'] = pd.to_datetime(df['报告日'])
    
    # 添加年份和季度信息
    df['year'] = df['报告日'].dt.year
    df['quarter'] = df['报告日'].apply(lambda x: parse_quarter_from_date(x)[0])
    df['quarter_name'] = df['报告日'].apply(lambda x: parse_quarter_from_date(x)[1])
    
    # 过滤掉非季度数据
    df_quarter = df[df['quarter'].notna()].copy()
    
    print(f"找到 {len(df_quarter)} 条季度数据")
    
    # 找到第一个包含完整4个季度数据的年份
    first_complete_year, df_quarter = find_first_complete_year(df)
    
    if first_complete_year is None:
        print("无法找到完整季度数据，跳过处理")
        return None
    
    # 只保留从第一个完整年份开始的数据
    df_filtered = df_quarter[df_quarter['year'] >= first_complete_year].copy()
    
    print(f"过滤后数据形状: {df_filtered.shape}")
    print(f"数据范围: {df_filtered['year'].min()} 到 {df_filtered['year'].max()}")
    
    # 创建一个字典来存储所有季度的累计数据，方便查找
    quarterly_dict = {}
    for idx, row in df_filtered.iterrows():
        year = row['year']
        quarter = row['quarter']
        key = f"{year}_Q{quarter}"
        quarterly_dict[key] = row
    
    print(f"季度数据字典包含 {len(quarterly_dict)} 个季度")
    
    # 按年份和季度排序
    sorted_quarters = sorted(quarterly_dict.keys())
    
    # 存储所有季度的实际数据
    all_quarterly_data = []
    
    for quarter_key in sorted_quarters:
        year, quarter = quarter_key.split('_')
        year = int(year)
        quarter = int(quarter[1])  # 提取季度数字
        
        current_row = quarterly_dict[quarter_key]
        
        # 计算实际值
        if quarter == 1:
            # Q1的实际值就是累计值
            actual_row = current_row.copy()
        else:
            # Q2、Q3、Q4的实际值 = 当前累计值 - 上一季度累计值
            prev_quarter = quarter - 1
            prev_key = f"{year}_Q{prev_quarter}"
            
            if prev_key in quarterly_dict:
                # 有上一季度数据，计算实际值
                prev_row = quarterly_dict[prev_key]
                actual_row = current_row.copy()
                
                # 对所有数值列进行减法运算
                for col in df.columns:
                    if col not in ['报告日', 'year', 'quarter', 'quarter_name']:
                        try:
                            current_val = pd.to_numeric(current_row[col], errors='coerce')
                            prev_val = pd.to_numeric(prev_row[col], errors='coerce')
                            
                            if pd.notna(current_val) and pd.notna(prev_val):
                                actual_row[col] = current_val - prev_val
                        except:
                            pass
            else:
                # 没有上一季度数据，使用当前累计值
                actual_row = current_row.copy()
        
        # 添加季度标识列
        actual_row['季度标识'] = quarter_key
        
        # 添加到列表中
        all_quarterly_data.append(actual_row)
    
    # 将所有季度数据合并为一个DataFrame
    df_merged = pd.DataFrame(all_quarterly_data)
    
    print(f"已提取季度数据: {len(df_merged)} 条记录")
    
    return df_merged

def calculate_ttm(df, report_type):
    """计算TTM数据"""
    print(f"\n计算 {report_type} 的TTM数据...")
    print(f"原始数据形状: {df.shape}")
    
    # 按报告日排序
    df = df.sort_values('报告日')
    
    # 确保报告日是datetime格式
    if df['报告日'].dtype != 'datetime64[ns]':
        df['报告日'] = pd.to_datetime(df['报告日'])
    
    # 创建TTM数据副本
    df_ttm = df.copy()
    
    # 获取所有数值列（排除非数值列）
    numeric_columns = []
    for col in df.columns:
        if col not in ['报告日', 'year', 'quarter', 'quarter_name', '季度标识']:
            try:
                # 尝试转换为数值类型
                pd.to_numeric(df[col], errors='raise')
                numeric_columns.append(col)
            except:
                pass
    
    print(f"找到 {len(numeric_columns)} 个数值列")
    
    # 对每个数值列计算TTM值
    for col in numeric_columns:
        # 使用滚动窗口计算TTM（滚动4个季度）
        df_ttm[f'{col}_TTM'] = df[col].rolling(window=4, min_periods=4).sum()
    
    # 只保留TTM列和标识列
    ttm_columns = ['报告日', 'year', 'quarter', 'quarter_name', '季度标识']
    ttm_columns.extend([f'{col}_TTM' for col in numeric_columns])
    
    df_ttm_final = df_ttm[ttm_columns].copy()
    
    # 重命名TTM列，去掉_TTM后缀
    column_mapping = {f'{col}_TTM': col for col in numeric_columns}
    df_ttm_final = df_ttm_final.rename(columns=column_mapping)
    
    # 过滤掉前3个季度（因为它们没有完整的TTM数据）
    # 只过滤那些所有TTM值都是NaN的行
    df_ttm_final['has_ttm_data'] = df_ttm_final[numeric_columns].notna().any(axis=1)
    df_ttm_final = df_ttm_final[df_ttm_final['has_ttm_data']].copy()
    df_ttm_final = df_ttm_final.drop(columns=['has_ttm_data'])
    
    print(f"TTM数据形状: {df_ttm_final.shape}")
    if len(df_ttm_final) > 0:
        print(f"TTM数据范围: {df_ttm_final['year'].min()} 到 {df_ttm_final['year'].max()}")
    
    return df_ttm_final

def analyze_company_financials(stock_code, company_name, output_dir=None):
    """
    总函数：获取公司的财务三表，计算季度数据和TTM数据
    
    参数:
        stock_code: 股票代码（带市场标识，如"sh600660"）
        company_name: 公司名称
        output_dir: 输出目录（可选，默认为 "./data/companies/<公司名>/"）
    
    返回:
        dict: 包含年度财务三表和TTM数据的字典
    """
    if output_dir is None:
        output_dir = build_company_output_dir(company_name)
    
    print(f"\n{'='*60}")
    print(f"开始分析 {company_name} 的财务数据")
    print(f"股票代码: {stock_code}")
    print(f"输出目录: {output_dir}")
    print(f"{'='*60}\n")
    
    # 第一步：获取年度财务三表
    print(f"\n{'='*60}")
    print(f"第一步：获取年度财务三表")
    print(f"{'='*60}\n")
    
    balance_sheet = fetch_and_clean_balance_sheet(stock_code, company_name)
    income_statement = fetch_and_clean_income_statement(stock_code, company_name)
    cash_flow = fetch_and_clean_cash_flow(stock_code, company_name)
    
    # 保存年度财务三表
    annual_dir = os.path.join(output_dir, "annual_reports")
    save_to_disk(balance_sheet, company_name, "balance_sheet", annual_dir)
    save_to_disk(income_statement, company_name, "income_statement", annual_dir)
    save_to_disk(cash_flow, company_name, "cash_flow", annual_dir)

    # 三张表全部失败则直接终止，避免返回“假成功”
    if balance_sheet is None and income_statement is None and cash_flow is None:
        print("错误: 三张财务报表均获取失败，本次任务终止")
        return None
    
    # 第二步：提取季度数据（利润表和现金流量表）
    print(f"\n{'='*60}")
    print(f"第二步：提取季度数据")
    print(f"{'='*60}\n")
    
    quarterly_dir = os.path.join(output_dir, "quarterly_data")
    os.makedirs(quarterly_dir, exist_ok=True)
    
    income_quarterly = None
    cash_flow_quarterly = None
    
    if income_statement is not None:
        income_quarterly = extract_quarterly_data(income_statement, "income_statement")
        if income_quarterly is not None:
            income_quarterly_file = os.path.join(quarterly_dir, f"{company_name}_income_statement_quarterly.csv")
            income_quarterly.to_csv(income_quarterly_file, index=False, encoding='utf-8-sig')
            print(f"利润表季度数据已保存到 {income_quarterly_file}")
    
    if cash_flow is not None:
        cash_flow_quarterly = extract_quarterly_data(cash_flow, "cash_flow")
        if cash_flow_quarterly is not None:
            cash_flow_quarterly_file = os.path.join(quarterly_dir, f"{company_name}_cash_flow_quarterly.csv")
            cash_flow_quarterly.to_csv(cash_flow_quarterly_file, index=False, encoding='utf-8-sig')
            print(f"现金流量表季度数据已保存到 {cash_flow_quarterly_file}")
    
    # 第三步：计算TTM数据（利润表和现金流量表）
    print(f"\n{'='*60}")
    print(f"第三步：计算TTM数据")
    print(f"{'='*60}\n")
    
    ttm_dir = os.path.join(output_dir, "TTM_data")
    os.makedirs(ttm_dir, exist_ok=True)
    
    income_ttm = None
    cash_flow_ttm = None
    
    if income_quarterly is not None:
        income_ttm = calculate_ttm(income_quarterly, "income_statement")
        if income_ttm is not None:
            income_ttm_file = os.path.join(ttm_dir, f"{company_name}_income_statement_TTM.csv")
            income_ttm.to_csv(income_ttm_file, index=False, encoding='utf-8-sig')
            print(f"利润表TTM数据已保存到 {income_ttm_file}")
    
    if cash_flow_quarterly is not None:
        cash_flow_ttm = calculate_ttm(cash_flow_quarterly, "cash_flow")
        if cash_flow_ttm is not None:
            cash_flow_ttm_file = os.path.join(ttm_dir, f"{company_name}_cash_flow_TTM.csv")
            cash_flow_ttm.to_csv(cash_flow_ttm_file, index=False, encoding='utf-8-sig')
            print(f"现金流量表TTM数据已保存到 {cash_flow_ttm_file}")
    
    # 返回结果
    result = {
        "company_name": company_name,
        "stock_code": stock_code,
        "output_dir": output_dir,
        "annual_reports": {
            "balance_sheet": balance_sheet,
            "income_statement": income_statement,
            "cash_flow": cash_flow
        },
        "quarterly_data": {
            "income_statement": income_quarterly,
            "cash_flow": cash_flow_quarterly
        },
        "ttm_data": {
            "income_statement": income_ttm,
            "cash_flow": cash_flow_ttm
        }
    }
    
    print(f"\n{'='*60}")
    print(f"财务分析完成！")
    print(f"数据保存在 {output_dir} 目录中")
    print(f"{'='*60}\n")
    
    return result


def fetch_company_financial_data(stock_code_or_name, company_name=None, output_dir=None):
    """
    仅获取并落盘公司财务数据，不执行绘图。

    参数:
        stock_code_or_name: 公司名称（如 '福耀玻璃'）或股票代码（如 'sh600660'）。
            若只传公司名，须将 company_name 留空，由 AkShare 股票列表（经
            stock_code_mapper，数据源 stock_info_a_code_name）解析为代码。
        company_name: 当第一个参数为股票代码时必填，为公司名称；为 None 时表示
            第一个参数即公司名并自动解析代码。
        output_dir: 输出目录（可选，默认 ./data/companies/<公司名>/）

    返回:
        dict: 财务数据分析结果；名称无法解析或拉取失败时可能为 None。
    """
    stock_code, resolved_company_name = resolve_stock_code_and_company_name(stock_code_or_name, company_name)
    if stock_code is None:
        return None

    if output_dir is None:
        output_dir = build_company_output_dir(resolved_company_name)

    return analyze_company_financials(stock_code, resolved_company_name, output_dir)

def analyze_and_plot_company(stock_code_or_name, company_name=None, output_dir=None, fetch_if_missing=True):
    """
    分析公司财务数据并绘制图表。

    参数:
        stock_code_or_name: 公司名称或股票代码；仅公司名时请将 company_name 置空，
            解析逻辑见 resolve_stock_code_and_company_name（AkShare stock_info_a_code_name）。
        company_name: 第一个参数为代码时必填。
        output_dir: 输出目录（可选，默认 ./data/companies/<公司名>/）
        fetch_if_missing: 本地数据缺失时是否自动获取，默认 True

    返回:
        dict: 包含分析结果和图表路径；解析或拉取失败时可能为 None。
    """
    # 导入画图模块
    from financial_plotter import plot_financial_analysis
    
    # 判断输入是股票代码还是公司名称
    stock_code, company_name = resolve_stock_code_and_company_name(stock_code_or_name, company_name)
    if stock_code is None:
        return None
    
    # 设置输出目录
    if output_dir is None:
        output_dir = build_company_output_dir(company_name)

    result = None
    if not has_local_financial_data(company_name, output_dir):
        if not fetch_if_missing:
            print(f"错误: {company_name} 的本地数据不完整，且 fetch_if_missing=False")
            print(f"请先运行 fetch_company_financial_data(...) 获取数据，目录: {output_dir}")
            return None

        print(f"\n{('='*60)}")
        print(f"{company_name} 的本地数据不完整，开始获取财务数据")
        print(f"{('='*60)}")
        result = analyze_company_financials(stock_code, company_name, output_dir)
        if result is None:
            print("错误: 财务数据获取失败")
            return None
    else:
        print(f"\n检测到 {company_name} 的本地数据，直接进入绘图流程")
    
    # 第二步：绘制图表
    print(f"\n{'='*60}")
    print(f"开始绘制图表")
    print(f"{'='*60}")
    
    chart_path = plot_financial_analysis(company_name, output_dir)
    
    # 返回结果
    return {
        "company_name": company_name,
        "stock_code": stock_code,
        "output_dir": output_dir,
        "chart_path": chart_path,
        "financial_data": result
    }


# 示例使用
if __name__ == "__main__":
    # 示例1：仅传公司名，由 AkShare 股票列表自动解析代码（推荐）
    fetch_result = fetch_company_financial_data("福耀玻璃")
    # 显式指定代码与公司名（可选）:
    # fetch_result = fetch_company_financial_data("sh600660", "福耀玻璃")
