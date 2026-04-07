#!/usr/bin/env python3
# 股票代码映射模块
# 使用akshare API动态获取公司名称到股票代码的映射

import akshare as ak
import pandas as pd
import os
from functools import lru_cache

# 缓存文件路径
STOCK_LIST_CACHE_FILE = "stock_list_cache.csv"
CACHE_EXPIRY_DAYS = 7
FUZZY_MATCH_WARN_LIMIT = 8


def get_exchange_prefix(stock_code):
    """
    根据股票代码获取交易所前缀
    
    参数:
        stock_code: 股票代码（纯数字格式，如"600660"）
    
    返回:
        str: 交易所前缀（"sh"、"sz"或"bj"），如果无法判断则返回None
    """
    if not stock_code:
        return None
    
    # 确保是字符串类型
    code_str = str(stock_code)
    
    # 移除可能存在的前缀
    if code_str.startswith(('sh', 'sz', 'bj')):
        code_str = code_str[2:]
    
    # 判断交易所
    if len(code_str) == 6 and code_str.isdigit():
        if code_str.startswith('6'):
            return 'sh'
        elif code_str.startswith(('0', '3')):
            return 'sz'
        elif code_str.startswith('8'):
            return 'bj'
    
    return None


def format_stock_code(stock_code):
    """
    格式化股票代码，添加交易所前缀
    
    参数:
        stock_code: 股票代码（可以是纯数字或带前缀）
    
    返回:
        str: 带交易所前缀的股票代码（如"sh600660"）
    """
    if not stock_code:
        return None
    
    # 确保是字符串类型
    code_str = str(stock_code)
    
    # 如果已经有前缀，直接返回
    if code_str.startswith(('sh', 'sz', 'bj')):
        return code_str
    
    # 添加交易所前缀
    prefix = get_exchange_prefix(code_str)
    if prefix:
        return f"{prefix}{code_str}"
    
    return code_str


def normalize_stock_code(stock_code):
    """
    标准化股票代码，移除交易所前缀
    
    参数:
        stock_code: 股票代码（可以是纯数字或带前缀）
    
    返回:
        str: 纯数字格式的股票代码（如"600660"）
    """
    if not stock_code:
        return None
    
    # 确保是字符串类型
    code_str = str(stock_code)
    
    # 移除前缀
    if code_str.startswith(('sh', 'sz', 'bj')):
        return code_str[2:]
    
    return code_str


def get_stock_list(use_cache=True):
    """
    获取A股股票列表
    
    参数:
        use_cache: 是否使用缓存（默认True）
    
    返回:
        DataFrame: 包含股票代码和名称的DataFrame
    """
    # 检查缓存文件是否存在且未过期
    if use_cache and os.path.exists(STOCK_LIST_CACHE_FILE):
        try:
            # 检查缓存文件的修改时间
            cache_time = os.path.getmtime(STOCK_LIST_CACHE_FILE)
            current_time = pd.Timestamp.now().timestamp()
            cache_age_days = (current_time - cache_time) / (24 * 60 * 60)
            
            if cache_age_days < CACHE_EXPIRY_DAYS:
                # 缓存未过期，直接读取
                df = pd.read_csv(STOCK_LIST_CACHE_FILE)
                # 确保code列是字符串类型，并补全前导零
                df['code'] = df['code'].astype(str).str.zfill(6)
                print(f"从缓存加载股票列表，共 {len(df)} 只股票")
                return df
        except Exception as e:
            print(f"读取缓存失败: {e}，将重新获取数据")
    
    # 获取最新的股票列表
    try:
        print("从akshare获取最新股票列表...")
        df = ak.stock_info_a_code_name()
        print(f"成功获取股票列表，共 {len(df)} 只股票")
        
        # 确保code列是字符串类型，并补全前导零
        df['code'] = df['code'].astype(str).str.zfill(6)
        
        # 保存到缓存文件
        df.to_csv(STOCK_LIST_CACHE_FILE, index=False, encoding='utf-8-sig')
        print(f"股票列表已缓存到 {STOCK_LIST_CACHE_FILE}")
        
        return df
    except Exception as e:
        print(f"获取股票列表失败: {e}")
        return None


@lru_cache(maxsize=1000)
def find_stock_code_by_name(company_name, use_cache=True):
    """
    根据公司名称查找股票代码。

    数据源为 AkShare stock_info_a_code_name()（经 get_stock_list，可本地缓存）。

    参数:
        company_name: 公司简称或全称
        use_cache: 是否使用股票列表缓存（默认 True）

    返回:
        str: 带交易所前缀的股票代码（如 sh600660）；找不到则 None。
        模糊匹配多条时仍返回第一条，并打印警告与部分候选。
    """
    if not company_name or not isinstance(company_name, str):
        return None
    
    # 获取股票列表
    df = get_stock_list(use_cache)
    if df is None:
        return None
    
    # 尝试精确匹配
    exact_match = df[df['name'] == company_name]
    if not exact_match.empty:
        raw_code = exact_match.iloc[0]['code']
        return format_stock_code(raw_code)
    
    # 尝试模糊匹配（包含关系）
    fuzzy_match = df[df['name'].str.contains(company_name, na=False)]
    if not fuzzy_match.empty:
        raw_code = fuzzy_match.iloc[0]['code']
        picked = format_stock_code(raw_code)
        if len(fuzzy_match) > 1:
            print(
                f"警告: 名称「{company_name}」模糊匹配到 {len(fuzzy_match)} 只股票，"
                f"将使用第一条: {picked}"
            )
            preview = fuzzy_match.head(FUZZY_MATCH_WARN_LIMIT)
            for _, row in preview.iterrows():
                print(f"  - {format_stock_code(row['code'])}  {row['name']}")
            if len(fuzzy_match) > FUZZY_MATCH_WARN_LIMIT:
                print(f"  ... 另有 {len(fuzzy_match) - FUZZY_MATCH_WARN_LIMIT} 条未列出")
        return picked
    
    return None


def find_company_name_by_code(stock_code, use_cache=True):
    """
    根据股票代码查找公司名称
    
    参数:
        stock_code: 股票代码
        use_cache: 是否使用缓存（默认True）
    
    返回:
        str: 公司名称，如果找不到则返回None
    """
    if not stock_code or not isinstance(stock_code, str):
        return None
    
    # 获取股票列表
    df = get_stock_list(use_cache)
    if df is None:
        return None
    
    # 标准化股票代码（移除前缀）
    normalized_code = normalize_stock_code(stock_code)
    
    # 确保code列是字符串类型
    df['code'] = df['code'].astype(str)
    
    # 尝试精确匹配
    exact_match = df[df['code'] == normalized_code]
    if not exact_match.empty:
        return exact_match.iloc[0]['name']
    
    # 尝试模糊匹配（包含关系）
    fuzzy_match = df[df['code'].str.contains(normalized_code, na=False)]
    if not fuzzy_match.empty:
        # 如果有多个匹配，返回第一个
        return fuzzy_match.iloc[0]['name']
    
    return None


def search_stocks(keyword, use_cache=True, limit=10):
    """
    根据关键词搜索股票
    
    参数:
        keyword: 搜索关键词
        use_cache: 是否使用缓存（默认True）
        limit: 返回结果数量限制（默认10）
    
    返回:
        DataFrame: 匹配的股票列表
    """
    if not keyword or not isinstance(keyword, str):
        return pd.DataFrame()
    
    # 获取股票列表
    df = get_stock_list(use_cache)
    if df is None:
        return pd.DataFrame()
    
    # 确保code列是字符串类型
    df['code'] = df['code'].astype(str)
    
    # 搜索股票代码或公司名称包含关键词的股票
    result = df[
        df['code'].str.contains(keyword, na=False) | 
        df['name'].str.contains(keyword, na=False)
    ]
    
    # 格式化股票代码（添加交易所前缀）
    if not result.empty:
        result = result.copy()
        result['formatted_code'] = result['code'].apply(format_stock_code)
        result = result[['formatted_code', 'name']]
        result.columns = ['code', 'name']
    
    return result.head(limit)


def clear_cache():
    """
    清除股票列表缓存
    """
    if os.path.exists(STOCK_LIST_CACHE_FILE):
        try:
            os.remove(STOCK_LIST_CACHE_FILE)
            print(f"已清除缓存文件: {STOCK_LIST_CACHE_FILE}")
            return True
        except Exception as e:
            print(f"清除缓存失败: {e}")
            return False
    else:
        print("缓存文件不存在")
        return False


# 便捷函数：直接使用akshare API查找股票代码
def infer_stock_code(company_name, use_cache=True):
    """
    根据公司名称推断股票代码（便捷函数）
    
    参数:
        company_name: 公司名称
        use_cache: 是否使用缓存（默认True）
    
    返回:
        str: 股票代码，如果无法推断则返回None
    """
    return find_stock_code_by_name(company_name, use_cache)


if __name__ == "__main__":
    # 测试代码
    print("="*60)
    print("测试股票代码映射模块")
    print("="*60)
    
    # 测试1: 获取股票列表
    print("\n1. 测试获取股票列表")
    df = get_stock_list()
    if df is not None:
        print(f"成功获取 {len(df)} 只股票")
        print(f"前5条数据:")
        print(df.head())
    
    # 测试2: 根据公司名称查找股票代码
    print("\n2. 测试根据公司名称查找股票代码")
    test_companies = [
        "福耀玻璃",
        "贵州茅台",
        "中国平安",
        "招商银行",
        "五粮液"
    ]
    
    for company in test_companies:
        stock_code = find_stock_code_by_name(company)
        if stock_code:
            print(f"✓ {company} -> {stock_code}")
        else:
            print(f"✗ {company} -> 未找到")
    
    # 测试3: 根据股票代码查找公司名称
    print("\n3. 测试根据股票代码查找公司名称")
    test_codes = [
        "sh600660",
        "sh600519",
        "sh601318",
        "sh600036",
        "sz000858"
    ]
    
    for code in test_codes:
        company_name = find_company_name_by_code(code)
        if company_name:
            print(f"✓ {code} -> {company_name}")
        else:
            print(f"✗ {code} -> 未找到")
    
    # 测试4: 搜索股票
    print("\n4. 测试搜索股票")
    search_results = search_stocks("银行", limit=5)
    print(f"搜索 '银行' 的结果:")
    print(search_results)
    
    print("\n" + "="*60)
    print("测试完成")
    print("="*60)
