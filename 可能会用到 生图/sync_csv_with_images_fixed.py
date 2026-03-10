#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
UniBeauty CSV与文件夹同步脚本 v2.0 (修复版)

目的：根据 processed_images 文件夹中的实际文件，
      同步删除 CSV 中对应的行

用法：
  python3 sync_csv_with_images_fixed.py products_final_filtered.csv
  python3 sync_csv_with_images_fixed.py products_final_filtered.csv --dry-run
"""

from __future__ import annotations

import argparse
from pathlib import Path
from collections import defaultdict

import pandas as pd


def get_expected_image_filename(row: dict) -> str | None:
    """
    根据CSV行推断期望的图片文件名
    
    格式：brand_product_id_hash.png
    例如：wosado_original_id_a1b2c3d4.png
    """
    brand = str(row.get("品牌") or "").strip().lower()
    brand = brand.replace(" ", "_").replace("-", "_")
    
    # 尝试多个产品ID字段
    product_id = str(row.get("原始产品ID") or row.get("Handle") or "").strip()
    
    # 尝试获取hash - 从图片文件名中提取
    img_filename = str(row.get("图片文件名") or "").strip()
    
    if not brand or not product_id:
        return None
    
    # 如果有图片文件名，直接使用它
    if img_filename and img_filename.endswith(".png"):
        return img_filename
    
    # 否则生成期望的文件名
    # 这里需要从URL生成hash
    import hashlib
    image_url = str(row.get("图片URL") or "").strip()
    if image_url:
        hash_val = hashlib.md5(image_url.encode()).hexdigest()[:8]
        return f"{brand}_{product_id}_{hash_val}.png"
    
    return None


def main() -> None:
    parser = argparse.ArgumentParser(
        description="根据processed_images文件夹同步CSV",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例：
  # 基本用法
  python3 sync_csv_with_images_fixed.py products_final_filtered.csv
  
  # 预览模式（只检查，不修改）
  python3 sync_csv_with_images_fixed.py products_final_filtered.csv --dry-run
  
  # 指定自定义图片文件夹
  python3 sync_csv_with_images_fixed.py products_final_filtered.csv --images-dir ./my_images
        """
    )
    
    parser.add_argument("csv_file", help="CSV 文件路径（products_final_filtered.csv 或 products_classified.csv）")
    parser.add_argument("--images-dir", default="processed_images",
                       help="处理后的图片文件夹（默认：processed_images）")
    parser.add_argument("--output", default="products_sync_cleaned.csv",
                       help="输出CSV文件名（默认：products_sync_cleaned.csv）")
    parser.add_argument("--dry-run", action="store_true",
                       help="只检查，不修改（预览模式）")
    parser.add_argument("--backup", action="store_true", default=True,
                       help="备份原始CSV（默认：True）")
    
    args = parser.parse_args()

    csv_path = Path(args.csv_file)
    img_dir = Path(args.images_dir)
    output_path = Path(args.output)
    
    # 检查输入文件
    if not csv_path.exists():
        raise SystemExit(f"❌ 找不到 CSV: {csv_path}")
    
    if not img_dir.exists():
        raise SystemExit(f"❌ 找不到图片文件夹: {img_dir}")

    print(f"\n{'='*70}")
    print(f"🔄 CSV与文件夹同步工具 v2.0 (修复版)")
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
        expected_filename = get_expected_image_filename(row.to_dict())
        
        if not expected_filename:
            # 无法生成文件名，保留该行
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
        print(f"⚠️  【预览模式】")
        print(f"   本次运行将删除 {len(missing_images)} 条记录")
        print(f"   要真正执行，请去掉 --dry-run 参数\n")
        return
    
    # 确认删除
    if missing_images:
        response = input(f"⚠️  确认删除这 {len(missing_images)} 条记录? (yes/no): ").strip().lower()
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
    if original_count > 0:
        print(f"   清理率：{(len(missing_images) / original_count * 100):.1f}%\n")
    
    print(f"📋 文件清单：")
    if args.backup:
        print(f"   - 原始文件备份：{backup_path}")
    print(f"   - 清理后的CSV：{output_path}\n")
    
    print(f"💡 下一步：")
    if missing_images:
        print(f"   1. 检查清理后的CSV是否正确")
        print(f"   2. 备份满意后，可以使用这个文件作为输入进行下一步处理")
    else:
        print(f"   所有图片都完好，可以直接进行后续处理")
    
    print()


if __name__ == "__main__":
    main()
