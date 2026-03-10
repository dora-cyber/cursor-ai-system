#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
🎀 动态新品标记脚本 v2.0 (修复版)

功能：根据产品的创建日期自动标记新品
      
📌 标记规则（每次运行时动态计算，基于【今天的日期】):

新品标记规则        | 颜色     | 备注
─────────────────────────────────────────────────
✨ 新品（0-30天）  | #FF6B6B  | 最近 30 天内创建
⭐ 次新（31-60天） | #FFD93D  | 31-60 天前创建
📦 常规产品        | #FFFFFF  | 60 天以上

输入: products_final_filtered.csv 或任何含创建时间的CSV
输出: 添加 3 列后的CSV

用法：
  python3 dynamic_new_product_marker_fixed.py products_final_filtered.csv
  python3 dynamic_new_product_marker_fixed.py products_final_filtered.csv --output marked.csv
"""

from __future__ import annotations

import argparse
from pathlib import Path
from datetime import datetime, timedelta
from typing import Optional, Tuple

import pandas as pd


def parse_created_date(date_str: str) -> Optional[datetime]:
    """
    解析创建日期字符串
    
    支持格式:
    - 2024-01-25
    - 2024-01-25T10:30:00
    - 2024-01-25T10:30:00Z
    - 2024-01-25T10:30:00+00:00
    """
    if not date_str or not isinstance(date_str, str):
        return None
    
    date_str = str(date_str).strip()
    
    # 尝试多种格式
    formats = [
        '%Y-%m-%d',
        '%Y-%m-%dT%H:%M:%S',
        '%Y-%m-%dT%H:%M:%SZ',
        '%Y-%m-%d %H:%M:%S',
    ]
    
    for fmt in formats:
        try:
            return datetime.strptime(date_str.split('+')[0].split('Z')[0], fmt)
        except ValueError:
            continue
    
    return None


def calculate_marker(created_date: Optional[datetime], today: datetime) -> Tuple[str, str, int]:
    """
    根据创建日期计算标记
    
    Returns:
        (marker, color, days_since_created)
    """
    
    if not created_date:
        return '', '#FFFFFF', -1
    
    days_since = (today - created_date).days
    
    if days_since < 0:
        # 日期在未来（错误数据）
        return '', '#FFFFFF', 0
    elif days_since <= 30:
        # 新品（最近 30 天）
        return '✨ 新品', '#FF6B6B', days_since
    elif days_since <= 60:
        # 次新（31-60 天）
        return '⭐ 次新', '#FFD93D', days_since
    else:
        # 常规产品（60+ 天）
        return '', '#FFFFFF', days_since


def main() -> None:
    parser = argparse.ArgumentParser(
        description="动态新品标记 - 按创建日期自动标记"
    )
    
    parser.add_argument("csv_file", help="CSV 文件路径（需包含创建时间列）")
    parser.add_argument("--output", default=None,
                       help="输出 CSV 文件名（默认：原文件名_marked.csv）")
    parser.add_argument("--date-column", default="创建时间",
                       help="日期列名（默认：创建时间）")
    
    args = parser.parse_args()
    
    csv_path = Path(args.csv_file)
    if not csv_path.exists():
        raise SystemExit(f"❌ 找不到 CSV: {csv_path}")
    
    # 默认输出文件名
    if args.output is None:
        output_path = csv_path.with_stem(f"{csv_path.stem}_marked")
    else:
        output_path = Path(args.output)
    
    print(f"\n{'='*70}")
    print(f"🎯 动态新品标记 v2.0 (修复版)")
    print(f"{'='*70}\n")
    
    # 读取 CSV
    print(f"📖 读取 CSV: {csv_path}")
    df = pd.read_csv(csv_path, encoding='utf-8').fillna('')
    total = len(df)
    print(f"   ✓ 共 {total} 个产品\n")
    
    # 检查日期列
    if args.date_column not in df.columns:
        print(f"❌ 找不到列 '{args.date_column}'")
        print(f"   可用的列: {', '.join(df.columns.tolist()[:5])}...")
        return
    
    # 获取今天的日期
    today = datetime.now()
    print(f"📅 今天的日期: {today.strftime('%Y-%m-%d')}\n")
    
    # 初始化新列
    df['new_product_marker'] = ''
    df['marker_color'] = '#FFFFFF'
    df['days_since_created'] = -1
    
    # 计算每个产品的标记
    print(f"🔍 计算标记...")
    
    new_count = 0
    next_new_count = 0
    regular_count = 0
    invalid_date_count = 0
    
    for idx, row in df.iterrows():
        if idx % 500 == 0 and idx > 0:
            print(f"   进度: {idx}/{total}")
        
        # 从日期列获取日期
        created_date_str = row.get(args.date_column, '')
        created_date = parse_created_date(created_date_str)
        
        if not created_date:
            invalid_date_count += 1
            df.at[idx, 'marker_color'] = '#FFFFFF'
            df.at[idx, 'new_product_marker'] = ''
            df.at[idx, 'days_since_created'] = -1
            continue
        
        # 计算标记
        marker, color, days = calculate_marker(created_date, today)
        
        df.at[idx, 'marker_color'] = color
        df.at[idx, 'new_product_marker'] = marker
        df.at[idx, 'days_since_created'] = days
        
        # 统计
        if days <= 30:
            new_count += 1
        elif days <= 60:
            next_new_count += 1
        else:
            regular_count += 1
    
    print(f"   ✓ 完成\n")
    
    # 保存结果
    print(f"💾 保存结果到: {output_path}")
    df.to_csv(output_path, index=False, encoding='utf-8')
    print(f"   ✓ 完成\n")
    
    # 统计信息
    print(f"{'='*70}")
    print(f"📊 标记统计")
    print(f"{'='*70}\n")
    
    print(f"✨ 新品（0-30天）: {new_count:6d}  ({new_count/total*100:5.1f}%)  🔴 #FF6B6B")
    print(f"⭐ 次新（31-60天）: {next_new_count:6d}  ({next_new_count/total*100:5.1f}%)  🟡 #FFD93D")
    print(f"📦 常规产品（60+天）: {regular_count:6d}  ({regular_count/total*100:5.1f}%)  ⚪ #FFFFFF")
    print(f"❓ 无效日期: {invalid_date_count:6d}  ({invalid_date_count/total*100:5.1f}%)\n")
    
    print(f"{'='*70}")
    print(f"✅ 新品标记完成")
    print(f"{'='*70}\n")
    
    print(f"💡 说明:")
    print(f"   • 标记会在每次运行时重新计算")
    print(f"   • 所有日期基准都是【今天】({today.strftime('%Y-%m-%d')})")
    print(f"   • 30 天后的新品会自动变成次新")
    print(f"   • 60 天后的次新会自动变成常规产品\n")
    
    print(f"📁 输出文件:")
    print(f"   {output_path}\n")


if __name__ == "__main__":
    main()
