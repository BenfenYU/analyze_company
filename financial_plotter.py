#!/usr/bin/env python3
# 财务数据可视化模块
# 用于绘制TTM和年度财务指标对比图表

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import os
from stock_code_mapper import find_stock_code_by_name as infer_stock_code


def load_financial_data(company_name, output_dir):
    """
    加载财务数据
    
    参数:
        company_name: 公司名称
        output_dir: 输出目录
    
    返回:
        dict: 包含所有财务数据的字典
    """
    # 定义文件路径
    ttm_income_file = f"{output_dir}/TTM_data/{company_name}_income_statement_TTM.csv"
    ttm_cash_flow_file = f"{output_dir}/TTM_data/{company_name}_cash_flow_TTM.csv"
    annual_income_file = f"{output_dir}/annual_reports/{company_name}_income_statement.csv"
    annual_cash_flow_file = f"{output_dir}/annual_reports/{company_name}_cash_flow.csv"
    annual_balance_sheet_file = f"{output_dir}/annual_reports/{company_name}_balance_sheet.csv"
    
    data = {}
    
    # 读取TTM数据
    if os.path.exists(ttm_income_file):
        data['ttm_income'] = pd.read_csv(ttm_income_file)
        data['ttm_income']['报告日'] = pd.to_datetime(data['ttm_income']['报告日'])
        data['ttm_income'] = data['ttm_income'].sort_values('报告日')
    else:
        data['ttm_income'] = None
        print(f"警告: TTM利润表数据不存在: {ttm_income_file}")
    
    if os.path.exists(ttm_cash_flow_file):
        data['ttm_cash_flow'] = pd.read_csv(ttm_cash_flow_file)
        data['ttm_cash_flow']['报告日'] = pd.to_datetime(data['ttm_cash_flow']['报告日'])
        data['ttm_cash_flow'] = data['ttm_cash_flow'].sort_values('报告日')
    else:
        data['ttm_cash_flow'] = None
        print(f"警告: TTM现金流量表数据不存在: {ttm_cash_flow_file}")
    
    # 读取年度数据
    if os.path.exists(annual_income_file):
        data['annual_income'] = pd.read_csv(annual_income_file)
        data['annual_income']['报告日'] = pd.to_datetime(data['annual_income']['报告日'])
        data['annual_income'] = data['annual_income'].sort_values('报告日')
    else:
        data['annual_income'] = None
        print(f"警告: 年度利润表数据不存在: {annual_income_file}")
    
    if os.path.exists(annual_cash_flow_file):
        data['annual_cash_flow'] = pd.read_csv(annual_cash_flow_file)
        data['annual_cash_flow']['报告日'] = pd.to_datetime(data['annual_cash_flow']['报告日'])
        data['annual_cash_flow'] = data['annual_cash_flow'].sort_values('报告日')
    else:
        data['annual_cash_flow'] = None
        print(f"警告: 年度现金流量表数据不存在: {annual_cash_flow_file}")
    
    if os.path.exists(annual_balance_sheet_file):
        data['annual_balance'] = pd.read_csv(annual_balance_sheet_file)
        data['annual_balance']['报告日'] = pd.to_datetime(data['annual_balance']['报告日'])
        data['annual_balance'] = data['annual_balance'].sort_values('报告日')
    else:
        data['annual_balance'] = None
        print(f"警告: 年度资产负债表数据不存在: {annual_balance_sheet_file}")
    
    return data


def calculate_inventory_analysis(df_ttm_income, df_annual_balance):
    """
    计算存货占TTM营收比重
    
    参数:
        df_ttm_income: TTM利润表数据
        df_annual_balance: 年度资产负债表数据
    
    返回:
        DataFrame: 包含存货分析数据的DataFrame
    """
    if df_ttm_income is None or df_annual_balance is None:
        return None
    
    # 过滤掉空值
    df_annual_balance = df_annual_balance.dropna(subset=['存货'])
    
    if len(df_annual_balance) == 0:
        return None
    
    # 转换金额为亿元单位
    df_inventory_analysis = df_annual_balance[['报告日', '存货']].copy()
    df_inventory_analysis['存货_亿元'] = df_inventory_analysis['存货'] / 1e8
    
    # 为每个资产负债表日期找到最近的TTM营业总收入
    df_inventory_analysis['TTM营业总收入_亿元'] = None
    df_inventory_analysis['存货占TTM营收比重'] = None
    
    for idx, row in df_inventory_analysis.iterrows():
        balance_date = row['报告日']
        
        # 找到最近的TTM数据（在资产负债表日期之前或等于该日期）
        ttm_data = df_ttm_income[df_ttm_income['报告日'] <= balance_date]
        
        if not ttm_data.empty:
            # 获取最近的TTM营业总收入
            nearest_ttm = ttm_data.iloc[-1]
            ttm_revenue = nearest_ttm['营业总收入'] / 1e8 if '营业总收入' in nearest_ttm else 0
            
            df_inventory_analysis.at[idx, 'TTM营业总收入_亿元'] = ttm_revenue
            
            # 计算比重
            if ttm_revenue > 0:
                ratio = (row['存货_亿元'] / ttm_revenue) * 100
                df_inventory_analysis.at[idx, '存货占TTM营收比重'] = ratio
    
    # 过滤掉没有TTM数据匹配的记录
    df_inventory_analysis = df_inventory_analysis.dropna(subset=['TTM营业总收入_亿元'])
    
    return df_inventory_analysis if len(df_inventory_analysis) > 0 else None


def plot_financial_analysis(company_name, output_dir=None, save_path=None):
    """
    绘制财务指标综合分析图表
    
    参数:
        company_name: 公司名称
        output_dir: 输出目录（可选，默认为"{company_name}_financial_analysis"）
        save_path: 保存路径（可选，默认为"{company_name}_财务指标综合分析.html"）
    
    返回:
        str: 保存的文件路径
    """
    if output_dir is None:
        output_dir = f"{company_name}_financial_analysis"
    
    if save_path is None:
        save_path = f"{company_name}_财务指标综合分析.html"
    
    print(f"\n开始绘制 {company_name} 的财务指标分析图表...")
    
    # 加载数据
    data = load_financial_data(company_name, output_dir)
    
    # 检查必要的数据是否存在
    if data['ttm_income'] is None or data['annual_income'] is None:
        print("错误: 缺少必要的利润表数据，无法绘制图表")
        return None
    
    # 过滤掉空值并转换单位
    df_ttm_income = data['ttm_income'].dropna(subset=['营业总收入']).copy()
    df_annual_income = data['annual_income'].dropna(subset=['营业总收入']).copy()
    
    df_ttm_income['营业总收入_亿元'] = df_ttm_income['营业总收入'] / 1e8
    df_annual_income['营业总收入_亿元'] = df_annual_income['营业总收入'] / 1e8
    
    # 处理现金流数据
    df_ttm_cash_flow = None
    df_annual_cash_flow = None
    
    if data['ttm_cash_flow'] is not None and data['annual_cash_flow'] is not None:
        df_ttm_cash_flow = data['ttm_cash_flow'].dropna(subset=['经营活动产生的现金流量净额']).copy()
        df_annual_cash_flow = data['annual_cash_flow'].dropna(subset=['经营活动产生的现金流量净额']).copy()
        
        df_ttm_cash_flow['经营活动产生的现金流量净额_亿元'] = df_ttm_cash_flow['经营活动产生的现金流量净额'] / 1e8
        df_annual_cash_flow['经营活动产生的现金流量净额_亿元'] = df_annual_cash_flow['经营活动产生的现金流量净额'] / 1e8
    
    # 计算存货分析数据
    df_inventory_analysis = calculate_inventory_analysis(data['ttm_income'], data['annual_balance'])
    
    # 创建子图（共享X轴）
    fig = make_subplots(
        rows=3, cols=1,
        subplot_titles=(
            f'{company_name} - TTM营业总收入 vs 年度营业总收入',
            f'{company_name} - TTM经营活动现金流 vs 年度经营活动现金流',
            f'{company_name} - 存货及占TTM总营收比重'
        ),
        vertical_spacing=0.12,
        shared_xaxes=True
    )
    
    # 添加第一个图表：营业总收入
    fig.add_trace(
        go.Scatter(
            x=df_ttm_income['报告日'],
            y=df_ttm_income['营业总收入_亿元'],
            mode='lines+markers',
            name='TTM营业总收入',
            line=dict(color='#1f77b4', width=2),
            marker=dict(size=4, color='#1f77b4'),
            hovertemplate='日期: %{x|%Y-%m-%d}<br>TTM营收: %{y:.2f} 亿元<extra></extra>',
            legendgroup='revenue'
        ),
        row=1, col=1
    )
    
    fig.add_trace(
        go.Scatter(
            x=df_annual_income['报告日'],
            y=df_annual_income['营业总收入_亿元'],
            mode='lines+markers',
            name='年度营业总收入',
            line=dict(color='#ff7f0e', width=2),
            marker=dict(size=6, color='#ff7f0e'),
            hovertemplate='日期: %{x|%Y-%m-%d}<br>年度营收: %{y:.2f} 亿元<extra></extra>',
            legendgroup='revenue'
        ),
        row=1, col=1
    )
    
    # 添加第二个图表：经营活动现金流
    if df_ttm_cash_flow is not None and df_annual_cash_flow is not None:
        fig.add_trace(
            go.Scatter(
                x=df_ttm_cash_flow['报告日'],
                y=df_ttm_cash_flow['经营活动产生的现金流量净额_亿元'],
                mode='lines+markers',
                name='TTM经营活动现金流',
                line=dict(color='#2ca02c', width=2),
                marker=dict(size=4, color='#2ca02c'),
                hovertemplate='日期: %{x|%Y-%m-%d}<br>TTM现金流: %{y:.2f} 亿元<extra></extra>',
                legendgroup='cashflow'
            ),
            row=2, col=1
        )
        
        fig.add_trace(
            go.Scatter(
                x=df_annual_cash_flow['报告日'],
                y=df_annual_cash_flow['经营活动产生的现金流量净额_亿元'],
                mode='lines+markers',
                name='年度经营活动现金流',
                line=dict(color='#9467bd', width=2),
                marker=dict(size=6, color='#9467bd'),
                hovertemplate='日期: %{x|%Y-%m-%d}<br>年度现金流: %{y:.2f} 亿元<extra></extra>',
                legendgroup='cashflow'
            ),
            row=2, col=1
        )
    
    # 添加第三个图表：存货及占TTM总营收比重
    if df_inventory_analysis is not None:
        fig.add_trace(
            go.Scatter(
                x=df_inventory_analysis['报告日'],
                y=df_inventory_analysis['存货_亿元'],
                mode='lines+markers',
                name='存货',
                line=dict(color='#d62728', width=2),
                marker=dict(size=6, color='#d62728'),
                hovertemplate='日期: %{x|%Y-%m-%d}<br>存货: %{y:.2f} 亿元<extra></extra>',
                legendgroup='inventory'
            ),
            row=3, col=1
        )
        
        fig.add_trace(
            go.Scatter(
                x=df_inventory_analysis['报告日'],
                y=df_inventory_analysis['存货占TTM营收比重'],
                mode='lines+markers',
                name='存货占TTM营收比重',
                line=dict(color='#8c564b', width=2, dash='dash'),
                marker=dict(size=6, color='#8c564b'),
                yaxis='y5',
                hovertemplate='日期: %{x|%Y-%m-%d}<br>占比: %{y:.2f}%<extra></extra>',
                legendgroup='inventory'
            ),
            row=3, col=1
        )
    
    # 设置图表布局
    fig.update_layout(
        height=1200,
        width=1400,
        template='plotly_white',
        margin=dict(l=80, r=80, t=120, b=80),
        showlegend=False
    )
    
    # 为第一个子图添加图例注释
    fig.add_annotation(
        text='<b>图例:</b><br>' +
             '<span style="color:#1f77b4">●</span> TTM营业总收入<br>' +
             '<span style="color:#ff7f0e">●</span> 年度营业总收入',
        x=0.02, y=0.95,
        xref='paper', yref='paper',
        xanchor='left', yanchor='top',
        showarrow=False,
        font=dict(size=10),
        bgcolor='rgba(255,255,255,0.8)',
        bordercolor='lightgray',
        borderwidth=1
    )
    
    # 为第二个子图添加图例注释
    if df_ttm_cash_flow is not None and df_annual_cash_flow is not None:
        fig.add_annotation(
            text='<b>图例:</b><br>' +
                 '<span style="color:#2ca02c">●</span> TTM经营活动现金流<br>' +
                 '<span style="color:#9467bd">●</span> 年度经营活动现金流',
            x=0.02, y=0.63,
            xref='paper', yref='paper',
            xanchor='left', yanchor='top',
            showarrow=False,
            font=dict(size=10),
            bgcolor='rgba(255,255,255,0.8)',
            bordercolor='lightgray',
            borderwidth=1
        )
    
    # 为第三个子图添加图例注释
    if df_inventory_analysis is not None:
        fig.add_annotation(
            text='<b>图例:</b><br>' +
                 '<span style="color:#d62728">●</span> 存货<br>' +
                 '<span style="color:#8c564b">--</span> 存货占TTM营收比重',
            x=0.02, y=0.31,
            xref='paper', yref='paper',
            xanchor='left', yanchor='top',
            showarrow=False,
            font=dict(size=10),
            bgcolor='rgba(255,255,255,0.8)',
            bordercolor='lightgray',
            borderwidth=1
        )
    
    # 设置Y轴属性
    fig.update_yaxes(
        title='金额（亿元）',
        showgrid=True,
        gridcolor='lightgray',
        row=1, col=1
    )
    
    fig.update_yaxes(
        title='金额（亿元）',
        showgrid=True,
        gridcolor='lightgray',
        row=2, col=1
    )
    
    fig.update_yaxes(
        title='金额（亿元）',
        showgrid=True,
        gridcolor='lightgray',
        row=3, col=1
    )
    
    # 设置第二个Y轴（比重）
    fig.update_layout(
        yaxis5=dict(
            title='比重（%）',
            overlaying='y3',
            side='right',
            showgrid=False
        )
    )
    
    # 设置X轴标签（只在底部显示）
    fig.update_xaxes(
        tickformat='%Y-%m',
        tickangle=-45,
        showgrid=True,
        gridcolor='lightgray',
        row=3, col=1
    )
    
    # 隐藏第一个和第二个子图的X轴标签
    fig.update_xaxes(showticklabels=False, row=1, col=1)
    fig.update_xaxes(showticklabels=False, row=2, col=1)
    
    # 保存为HTML文件
    fig.write_html(save_path)
    print(f"图表已保存到 {save_path}")
    
    # 打印统计信息
    print(f"\n图表统计信息:")
    print(f"营业总收入: TTM {len(df_ttm_income)} 个数据点, 年度 {len(df_annual_income)} 个数据点")
    if df_ttm_cash_flow is not None and df_annual_cash_flow is not None:
        print(f"经营活动现金流: TTM {len(df_ttm_cash_flow)} 个数据点, 年度 {len(df_annual_cash_flow)} 个数据点")
    if df_inventory_analysis is not None:
        print(f"存货分析: {len(df_inventory_analysis)} 个数据点")
        print(f"平均存货: {df_inventory_analysis['存货_亿元'].mean():.2f} 亿元")
        print(f"平均存货占TTM营收比重: {df_inventory_analysis['存货占TTM营收比重'].mean():.2f}%")
    
    return save_path


# 便捷函数：输入公司名称或股票代码，自动获取数据并绘图
def analyze_and_plot_company(stock_code_or_name, company_name=None, output_dir=None):
    """
    分析公司财务数据并绘制图表
    
    参数:
        stock_code_or_name: 股票代码（如"sh600660"）或公司名称
        company_name: 公司名称（如果第一个参数是股票代码，则必须提供）
        output_dir: 输出目录（可选）
    
    返回:
        dict: 包含分析结果和图表路径的字典
    """
    # 判断输入是股票代码还是公司名称
    if company_name is None:
        # 假设输入是公司名称，需要查找对应的股票代码
        company_name = stock_code_or_name
        # 尝试从公司名称推断股票代码
        stock_code = infer_stock_code(company_name)
        if stock_code is None:
            print(f"错误: 无法从公司名称 '{company_name}' 推断股票代码")
            print("请直接提供股票代码（如'sh600660'）")
            return None
    else:
        stock_code = stock_code_or_name
    
    # 导入pipeline模块
    from financial_analysis_pipeline import analyze_company_financials
    
    # 设置输出目录
    if output_dir is None:
        output_dir = f"{company_name}_financial_analysis"
    
    # 第一步：获取财务数据
    print(f"\n{'='*60}")
    print(f"开始获取 {company_name} 的财务数据")
    print(f"{'='*60}")
    
    result = analyze_company_financials(stock_code, company_name, output_dir)
    
    if result is None:
        print("错误: 财务数据获取失败")
        return None
    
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
    # 示例1：使用公司名称
    # result = analyze_and_plot_company("福耀玻璃")
    
    # 示例2：使用股票代码和公司名称
    result = analyze_and_plot_company("sh600660", "福耀玻璃")
    
    if result:
        print(f"\n分析完成!")
        print(f"公司名称: {result['company_name']}")
        print(f"股票代码: {result['stock_code']}")
        print(f"图表路径: {result['chart_path']}")