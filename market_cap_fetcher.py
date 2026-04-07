#!/usr/bin/env python3
# 获取A股总市值的工具函数

import akshare as ak
import pandas as pd
import os

def get_a_stock_total_market_cap(save_path=None):
    """
    获取A股总市值数据并保存到磁盘
    
    参数:
        save_path: 保存文件的路径，默认为当前目录下的 'a_stock_market_cap.csv'
    
    返回:
        pd.DataFrame: A股总市值数据
    """
    print("开始获取A股总市值数据...")
    
    try:
        # 调用akshare接口获取巴菲特指标数据
        df_buffett = ak.stock_buffett_index_lg()
        
        print(f"成功获取数据，形状: {df_buffett.shape}")
        print(f"列名: {df_buffett.columns.tolist()}")
        
        # 按日期排序（最新的在前面）
        df_buffett = df_buffett.sort_values('日期', ascending=False)
        
        # 打印最新数据
        print("\n最新A股总市值数据:")
        latest_data = df_buffett.iloc[0]
        print(f"日期: {latest_data['日期']}")
        print(f"A股总市值: {latest_data['总市值']} 万亿元")
        print(f"GDP: {latest_data['GDP']} 万亿元")
        
        # 计算巴菲特指标
        if '总市值' in latest_data and 'GDP' in latest_data:
            buffett_ratio = (latest_data['总市值'] / latest_data['GDP']) * 100
            print(f"巴菲特指标: {buffett_ratio:.2f}%")
        
        # 保存数据到磁盘
        if save_path is None:
            save_path = 'a_stock_market_cap.csv'
        
        df_buffett.to_csv(save_path, index=False, encoding='utf-8-sig')
        print(f"\n数据已保存到: {os.path.abspath(save_path)}")
        
        return df_buffett
        
    except Exception as e:
        print(f"获取数据失败: {e}")
        return None

def get_latest_a_stock_market_cap():
    """
    获取最新的A股总市值
    
    返回:
        dict: 包含最新A股总市值信息的字典
    """
    df = get_a_stock_total_market_cap()
    
    if df is not None and not df.empty:
        latest_data = df.iloc[0]
        # 计算巴菲特指标
        buffett_ratio = None
        if '总市值' in latest_data and 'GDP' in latest_data:
            buffett_ratio = (latest_data['总市值'] / latest_data['GDP']) * 100
        
        return {
            '日期': latest_data['日期'],
            'A股总市值(万亿元)': latest_data['总市值'],
            'GDP(万亿元)': latest_data['GDP'],
            '巴菲特指标(%)': buffett_ratio
        }
    else:
        return None

if __name__ == "__main__":
    # 测试获取A股总市值
    print("=" * 60)
    print("测试获取A股总市值")
    print("=" * 60)
    
    # 获取并保存数据
    df = get_a_stock_total_market_cap()
    
    if df is not None:
        print("\n" + "=" * 60)
        print("数据获取成功!")
        print("=" * 60)
        
        # 测试获取最新市值
        latest_info = get_latest_a_stock_market_cap()
        if latest_info:
            print("\n最新A股总市值信息:")
            for key, value in latest_info.items():
                print(f"{key}: {value}")
    else:
        print("\n数据获取失败!")
