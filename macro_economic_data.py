#!/usr/bin/env python3
# 宏观经济数据获取函数

import akshare as ak
import pandas as pd
import os
from datetime import datetime

def get_urban_unemployment_rate(save_dir=None, save_filename=None, separate_by_item=True):
    """
    获取城镇人口失业率数据
    
    参数:
        save_dir: 保存数据的目录，默认为当前目录下的 'macro_data' 文件夹
        save_filename: 保存数据的文件名，默认为 'urban_unemployment_rate.csv'
        separate_by_item: 是否按item列将不同类型的失业率分别保存到单独的csv文件
    
    返回:
        pd.DataFrame: 城镇人口失业率数据
    """
    print("开始获取城镇人口失业率数据...")
    
    try:
        # 调用akshare接口获取城镇人口失业率数据
        df = ak.macro_china_urban_unemployment()
        print(f"成功获取数据，形状: {df.shape}")
        print(f"列名: {df.columns.tolist()}")
        
        # 转换date列为datetime格式
        df['date'] = pd.to_datetime(df['date'], format='%Y%m')
        print("\n已将date列转换为datetime格式")
        
        # 查看数据前几行
        print("\n数据前5行:")
        print(df.head())
        
        # 处理数据目录
        if save_dir is None:
            save_dir = os.path.join(os.getcwd(), 'macro_data')
        
        # 创建失业率子文件夹
        unemployment_dir = os.path.join(save_dir, 'unemployment')
        os.makedirs(unemployment_dir, exist_ok=True)
        print(f"数据将保存到目录: {unemployment_dir}")
        
        # 处理文件名
        if save_filename is None:
            save_filename = 'urban_unemployment_rate.csv'
        
        # 完整保存路径
        save_path = os.path.join(unemployment_dir, save_filename)
        
        # 保存数据
        df.to_csv(save_path, index=False, encoding='utf-8-sig')
        print(f"数据已保存到: {os.path.abspath(save_path)}")
        
        # 按item列将不同类型的失业率分别保存到单独的csv文件
        if separate_by_item:
            print("\n按item列将不同类型的失业率分别保存到单独的csv文件...")
            
            # 获取所有不同的item值
            items = df['item'].unique()
            print(f"找到 {len(items)} 种不同类型的失业率数据:")
            print(items)
            
            # 为每种类型创建单独的文件
            for item in items:
                # 提取该类型的数据
                item_df = df[df['item'] == item].copy()
                
                # 生成文件名（将中文转换为英文，或使用原中文名称）
                # 使用原中文名称作为文件名
                item_filename = f"unemployment_{item.replace(' ', '_').replace('—', '-')}.csv"
                item_path = os.path.join(unemployment_dir, item_filename)
                
                # 保存数据
                item_df.to_csv(item_path, index=False, encoding='utf-8-sig')
                print(f"{item} 数据已保存到: {os.path.abspath(item_path)}")
        
        return df
        
    except Exception as e:
        print(f"获取数据失败: {e}")
        return None

def get_disposable_income(save_dir=None, save_filename=None, period="2016-2025"):
    """
    获取居民可支配收入数据
    
    参数:
        save_dir: 保存数据的目录，默认为当前目录下的 'macro_data' 文件夹
        save_filename: 保存数据的文件名，默认为 'disposable_income.csv'
        period: 时间区间，默认为2016-2025年（过去10年）
    
    返回:
        pd.DataFrame: 居民可支配收入数据
    """
    print("开始获取居民可支配收入数据...")
    
    try:
        # 调用akshare接口获取居民可支配收入数据
        # 使用用户提供的正确路径
        path = "人民生活 > 全国居民人均收入情况"
        print(f"使用路径: {path}")
        print(f"时间区间: {period}")
        
        df = ak.macro_china_nbs_nation(
            kind="季度数据",
            path=path,
            period=period
        )
        
        print(f"成功获取数据，形状: {df.shape}")
        print(f"列名: {df.columns.tolist()}")
        
        # 查看数据前几行
        print("\n数据前5行:")
        print(df.head())
        
        # 处理数据
        print("\n开始处理数据...")
        
        # 1. 将列头转换为datetime格式
        print("将列头转换为datetime格式...")
        date_columns = []
        for col in df.columns:
            # 解析季度格式，如"2025年第四季度" -> "2025-12"
            year = col.split("年")[0]
            quarter_str = col.split("年")[1].replace("季度", "")
            # 将中文季度转换为数字
            quarter_map = {"第一": 1, "第二": 2, "第三": 3, "第四": 4}
            quarter = quarter_map[quarter_str]
            month = str(int(quarter) * 3)
            date_str = f"{year}-{month}"
            date_columns.append(pd.to_datetime(date_str))
        
        # 重新设置列名
        df.columns = date_columns
        
        # 2. 删除增长率的行
        print("删除增长率的行...")
        # 识别增长率的行（包含"增长"关键字）
        growth_rate_rows = df.index[df.index.str.contains("增长")]
        df = df.drop(growth_rate_rows)
        
        # 3. 计算TTM（Trailing Twelve Months）可支配收入
        print("计算TTM可支配收入...")
        # 首先按时间顺序排序列（从最旧到最新）
        df_sorted = df.sort_index(axis=1)
        
        # 1. 计算每个季度的数值
        print("计算每个季度的数值...")
        quarterly_df = df_sorted.copy()
        # 遍历每个年份
        years = sorted(set([col.year for col in quarterly_df.columns]))
        for year in years:
            # 获取该年份的所有季度
            year_cols = [col for col in quarterly_df.columns if col.year == year]
            # 按季度排序
            year_cols.sort()
            # 计算每个季度的数值
            for i in range(1, len(year_cols)):
                current_col = year_cols[i]
                previous_col = year_cols[i-1]
                # 用当前季度累计值减去上一季度累计值
                quarterly_df[current_col] = df_sorted[current_col] - df_sorted[previous_col]
                print(f"计算 {current_col.strftime('%Y-%m')} 的季度值: {quarterly_df.iloc[0, quarterly_df.columns.get_loc(current_col)]:.2f}")
        
        # 2. 计算TTM（过去12个月的总和）
        print("计算TTM...")
        # 创建一个新的DataFrame来存储TTM结果
        ttm_df = quarterly_df.copy()
        # 遍历每个季度
        for i in range(3, len(ttm_df.columns)):
            # 获取当前列的年份
            current_year = ttm_df.columns[i].year
            # 只有2016年Q4及以后的季度才计算TTM
            if current_year > 2016 or (current_year == 2016 and ttm_df.columns[i].month == 12):
                # TTM值 = 当前季度 + 前3个季度的总和
                ttm_value = quarterly_df.iloc[:, i] + quarterly_df.iloc[:, i-1] + quarterly_df.iloc[:, i-2] + quarterly_df.iloc[:, i-3]
                ttm_df.iloc[:, i] = ttm_value
                print(f"计算 {ttm_df.columns[i].strftime('%Y-%m')} 的TTM: {ttm_df.iloc[0, i]:.2f}")
            else:
                # 2016年Q1-Q3不计算TTM，保持季度值
                print(f"跳过 {ttm_df.columns[i].strftime('%Y-%m')} 的TTM计算")
        
        # 按时间顺序排序（从最新到最旧）
        ttm_df = ttm_df.sort_index(axis=1, ascending=False)
        
        print("\n处理后的数据形状:", ttm_df.shape)
        print("处理后的数据列:", ttm_df.columns.tolist())
        print("\n处理后的数据前5行:")
        print(ttm_df.head())
        
        # 处理数据目录
        if save_dir is None:
            save_dir = os.path.join(os.getcwd(), 'macro_data')
        
        # 创建居民收入子文件夹
        income_dir = os.path.join(save_dir, 'income')
        os.makedirs(income_dir, exist_ok=True)
        print(f"数据将保存到目录: {income_dir}")
        
        # 处理文件名
        if save_filename is None:
            save_filename = 'disposable_income.csv'
        
        # 完整保存路径
        save_path = os.path.join(income_dir, save_filename)
        
        # 保存原始数据
        df.to_csv(save_path, index=True, encoding='utf-8-sig')
        print(f"原始数据已保存到: {os.path.abspath(save_path)}")
        
        # 保存TTM处理后的数据
        ttm_filename = 'disposable_income_ttm.csv'
        ttm_path = os.path.join(income_dir, ttm_filename)
        ttm_df.to_csv(ttm_path, index=True, encoding='utf-8-sig')
        print(f"TTM处理后的数据已保存到: {os.path.abspath(ttm_path)}")
        
        return ttm_df
        
    except Exception as e:
        print(f"获取数据失败: {e}")
        return None

def get_macro_data(data_type, **kwargs):
    """
    获取宏观经济数据的通用函数
    
    参数:
        data_type: 数据类型，如 'urban_unemployment', 'disposable_income' 等
        **kwargs: 其他参数
    
    返回:
        pd.DataFrame: 宏观经济数据
    """
    if data_type == 'urban_unemployment':
        return get_urban_unemployment_rate(**kwargs)
    elif data_type == 'disposable_income':
        return get_disposable_income(**kwargs)
    else:
        print(f"不支持的数据类型: {data_type}")
        return None

def process_unemployment_data(df):
    """
    处理失业率数据，提取全国城镇调查失业率
    
    参数:
        df: 原始失业率数据
    
    返回:
        pd.DataFrame: 处理后的全国城镇调查失业率数据
    """
    if df is None:
        return None
    
    # 提取全国城镇调查失业率数据
    urban_unemployment = df[df['item'] == '全国城镇调查失业率'].copy()
    
    # 重命名列
    urban_unemployment = urban_unemployment.rename(columns={
        'date': '月份',
        'value': '城镇调查失业率'
    })
    
    # 保留需要的列
    urban_unemployment = urban_unemployment[['月份', '城镇调查失业率']]
    
    # 按日期排序
    urban_unemployment = urban_unemployment.sort_values('月份')
    
    return urban_unemployment


def get_money_supply():
    """
    获取货币供应量数据
    使用akshare的macro_china_supply_of_money接口
    """
    print("\n" + "="*60)
    print("获取货币供应量数据")
    print("="*60)
    
    try:
        # 调用接口获取货币供应量数据
        print("开始获取货币供应量数据...")
        money_supply_df = ak.macro_china_supply_of_money()
        print(f"成功获取数据，形状: {money_supply_df.shape}")
        
        # 将时间列转换为datetime格式
        print("\n将时间列转换为datetime格式...")
        # 处理统计时间列，将格式如"2026.2"转换为"2026-02-01"
        money_supply_df['统计时间'] = pd.to_datetime(money_supply_df['统计时间'].astype(str).str.replace('.', '-') + '-01', format='%Y-%m-%d')
        print(f"时间列类型: {money_supply_df['统计时间'].dtype}")
        
        # 查看数据结构
        print("\n数据前5行:")
        print(money_supply_df.head())
        
        # 确保存储目录存在
        output_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'macro_data', 'money_supply')
        os.makedirs(output_dir, exist_ok=True)
        print(f"\n数据将保存到目录: {output_dir}")
        
        # 保存数据
        output_file = os.path.join(output_dir, 'money_supply.csv')
        money_supply_df.to_csv(output_file, index=False, encoding='utf-8-sig')
        print(f"数据已保存到: {output_file}")
        
        print("\n" + "="*60)
        print("货币供应量数据获取成功!")
        print("="*60)
        print(f"数据形状: {money_supply_df.shape}")
        print(f"时间列类型: {money_supply_df['统计时间'].dtype}")
        print(f"数据列: {money_supply_df.columns.tolist()}")
        
        return money_supply_df
    except Exception as e:
        print(f"获取货币供应量数据失败: {e}")
        return None


if __name__ == "__main__":
    # 测试获取城镇人口失业率数据
    print("=" * 60)
    print("测试获取城镇人口失业率数据")
    print("=" * 60)
    
    # 获取并保存数据
    df = get_urban_unemployment_rate(separate_by_item=True)
    
    if df is not None:
        print("\n" + "=" * 60)
        print("数据获取成功!")
        print("=" * 60)
        print(f"数据形状: {df.shape}")
        print(f"date列类型: {df['date'].dtype}")
        
        # 处理数据，提取全国城镇调查失业率
        processed_df = process_unemployment_data(df)
        if processed_df is not None:
            print(f"\n处理后的数据形状: {processed_df.shape}")
            print(f"数据范围: {processed_df['月份'].min().strftime('%Y-%m')} 到 {processed_df['月份'].max().strftime('%Y-%m')}")
            print(f"最新失业率: {processed_df.iloc[-1]['城镇调查失业率']}%")
            
            # 保存处理后的数据
            save_dir = os.path.join(os.getcwd(), 'macro_data')
            unemployment_dir = os.path.join(save_dir, 'unemployment')
            processed_save_path = os.path.join(unemployment_dir, 'urban_unemployment_rate_processed.csv')
            processed_df.to_csv(processed_save_path, index=False, encoding='utf-8-sig')
            print(f"\n处理后的数据已保存到: {os.path.abspath(processed_save_path)}")
    else:
        print("\n数据获取失败，请检查网络连接或akshare库版本。")
    
    # 测试获取居民可支配收入数据
    print("\n" + "=" * 60)
    print("测试获取居民可支配收入数据")
    print("=" * 60)
    
    # 获取并保存数据
    income_df = get_disposable_income()
    
    if income_df is not None:
        print("\n" + "=" * 60)
        print("居民可支配收入数据获取成功!")
        print("=" * 60)
        print(f"数据形状: {income_df.shape}")
        print(f"数据列: {income_df.columns.tolist()}")
    else:
        print("\n居民可支配收入数据获取失败，请检查网络连接或akshare库版本。")
    
    # 测试获取货币供应量数据
    print("\n" + "=" * 60)
    print("测试获取货币供应量数据")
    print("=" * 60)
    
    # 获取并保存数据
    money_df = get_money_supply()
    
    if money_df is not None:
        print("\n" + "=" * 60)
        print("货币供应量数据获取成功!")
        print("=" * 60)
        print(f"数据形状: {money_df.shape}")
        print(f"数据列: {money_df.columns.tolist()}")
    else:
        print("\n货币供应量数据获取失败，请检查网络连接或akshare库版本。")
