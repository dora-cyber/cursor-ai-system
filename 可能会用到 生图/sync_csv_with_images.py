#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
UniBeauty CSV与文件夹同步脚本 v1.0

目的：根据 processed_images 文件夹中的实际文件，
      同步删除 products_classified.csv 中对应的行

原理：
  1. 读取 products_classified.csv
  2. 扫描 processed_images 文件夹找到所有现存图片
  3. 识别哪些CSV行对应的图片已被删除
  4. 从CSV中删除这些行
  5. 生成新的 products_classified_cleaned.csv

用法：python3 sync_csv_with_images.py products_classified.csv
     或：python3 sync_csv_with_images.py products_classified.csv --processed-images ./processed_images
"""

from __future__ import annotations

import argparse
from pathlib import Path
from collections import defaultdict

import pandas as pd


def get_expected_image_filename(row: dict) -> str | None:
    """
    根据CSV行推断期望的图片文件名
    
    格式：brand_product_id_image_index.png
    例如：wosado_123_1.png
    """
    brand = str(row.get("品牌") or "").strip().lower()
    original_id = str(row.get("original_product_id") or "").strip()
    img_index = str(row.get("image_index") or "1").strip()
    
    if not brand or not original_id:
        return None
    
    # 生成期望的文件名
    return f"{brand}_{original_id}_{img_index}.png"


def main() -> None:
    parser = argparse.ArgumentParser(
        description="根据processed_images文件夹同步CSV",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例：
  # 默认使用 processed_images 文件夹
  python3 sync_csv_with_images.py products_classified.csv
  
  # 指定自定义文件夹
  python3 sync_csv_with_images.py products_classified.csv --processed-images ./my_images
  
  # 只检查，不修改（--dry-run）
  python3 sync_csv_with_images.py products_classified.csv --dry-run
        """
    )
    
    parser.add_argument("csv_file", help="products_classified.csv 路径")
    parser.add_argument("--processed-images", default="processed_images",
                       help="处理后的图片文件夹（默认：processed_images）")
    parser.add_argument("--output", default="products_classified_cleaned.csv",
                       help="输出CSV文件名（默认：products_classified_cleaned.csv）")
    parser.add_argument("--dry-run", action="store_true",
                       help="只检查，不修改（预览模式）")
    parser.add_argument("--backup", action="store_true", default=True,
                       help="备份原始CSV（默认：True）")
    
    args = parser.parse_args()

    csv_path = Path(args.csv_file)
    img_dir = Path(args.processed_images)
    output_path = Path(args.output)
    
    # 检查输入文件
    if not csv_path.exists():
        raise SystemExit(f"❌ 找不到 CSV: {csv_path}")
    
    if not img_dir.exists():
        raise SystemExit(f"❌ 找不到图片文件夹: {img_dir}")

    print(f"\n{'='*70}")
    print(f"🔄 CSV与文件夹同步工具")
    print(f"{'='*70}\n")
    
    # 读取CSV
    print(f"📖 读取CSV：{csv_path}")
    df = pd.read_csv(csv_path, encoding="utf-8")
    original_count = len(df)
    print(f"   ✓ 加载了 {original_count} 条记录\n")
    
    # 扫描图片文件夹
    print(f"📁 扫描图片文件夹：{img_dir}")
    image_files = set()
    for img_file in img_dir.glob("*.png"):
        image_files.add(img_file.name)
    print(f"   ✓ 找到 {len(image_files)} 张图片\n")
    
    # 找出要删除的行
    print(f"🔍 检查对应关系...")
    to_delete_indices = []
    missing_images = []
    
    for idx, row in df.iterrows():
        expected_filename = get_expected_image_filename(row)
        
        if not expected_filename:
            # 无法生成文件名，跳过
            continue
        
        # 检查文件是否存在
        if expected_filename not in image_files:
            to_delete_indices.append(idx)
            missing_images.append({
                "row": idx,
                "brand": row.get("品牌", "Unknown"),
                "title": row.get("产品标题", "Unknown"),
                "expected_file": expected_filename,
            })
    
    print(f"   ✓ 检查完毕\n")
    
    # 显示检查结果
    print(f"{'='*70}")
    print(f"📊 检查结果")
    print(f"{'='*70}\n")
    
    print(f"原始记录数：{original_count}")
    print(f"图片存在：{original_count - len(missing_images)}")
    print(f"图片缺失（将删除）：{len(missing_images)}\n")
    
    if missing_images:
        print(f"【将删除的产品记录】")
        for item in missing_images[:10]:  # 只显示前10个
            print(f"  行#{item['row']:4d} | {item['brand']:20s} | {item['title'][:40]}")
        
        if len(missing_images) > 10:
            print(f"  ... 还有 {len(missing_images) - 10} 个\n")
        else:
            print()
    
    # 预览模式
    if args.dry_run:
        print(f"\n⚠️  【预览模式】")
        print(f"   本次运行将删除 {len(missing_images)} 条记录")
        print(f"   要真正执行，请去掉 --dry-run 参数\n")
        return
    
    # 确认删除
    if missing_images:
        response = input(f"\n⚠️  确认删除这 {len(missing_images)} 条记录? (yes/no): ").strip().lower()
        if response not in ("yes", "y"):
            print(f"❌ 已取消操作\n")
            return
    
    # 执行删除
    if missing_images:
        print(f"\n🗑️  删除对应的CSV行...")
        df_cleaned = df.drop(to_delete_indices)
        print(f"   ✓ 删除了 {len(missing_images)} 条记录")
    else:
        print(f"\n✅ 所有产品的图片都存在，无需删除")
        df_cleaned = df
    
    # 保存清理后的CSV
    print(f"\n💾 保存清理后的CSV...")
    
    # 备份原始文件
    if args.backup:
        backup_path = csv_path.with_stem(f"{csv_path.stem}_backup")
        df.to_csv(backup_path, index=False, encoding="utf-8")
        print(f"   ✓ 原始文件已备份：{backup_path}")
    
    # 保存新文件
    df_cleaned.to_csv(output_path, index=False, encoding="utf-8")
    print(f"   ✓ 清理后的CSV已保存：{output_path}\n")
    
    # 最终统计
    print(f"{'='*70}")
    print(f"✅ 同步完成")
    print(f"{'='*70}\n")
    
    print(f"📈 最终统计：")
    print(f"   原始记录数：{original_count}")
    print(f"   删除记录数：{len(missing_images)}")
    print(f"   保留记录数：{len(df_cleaned)}")
    print(f"   清理率：{(len(missing_images) / original_count * 100):.1f}%\n")
    
    print(f"📋 文件清单：")
    if args.backup:
        print(f"   - 原始文件备份：{backup_path}")
    print(f"   - 清理后的CSV：{output_path}\n")
    
    print(f"💡 下一步：")
    if missing_images:
        print(f"   1. 检查清理后的CSV是否正确")
        print(f"   2. 备份满意后，可以覆盖原文件：")
        print(f"      mv {output_path} {csv_path}")
        print(f"   3. 运行图片处理脚本处理保留的图片")
    else:
        print(f"   所有图片都完好，可以直接进行后续处理")
    
    print()


if __name__ == "__main__":
    main()
