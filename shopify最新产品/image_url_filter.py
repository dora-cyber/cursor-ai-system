#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
🎀 UniBeauty 图片URL筛选器 v1.0

功能：
  在爬虫之后、抠图之前，过滤掉不需要的图片URL
  
过滤规则：
  1. 组合套装图片 - 一个页面里有多个假睫毛产品（根据URL/标题判断）
  2. 非睫毛产品 - URL或标题包含卫衣、指甲等不相关产品

输入: products_classified.csv 或其他爬虫输出
输出: products_filtered_images.csv（过滤后的数据）

用法:
  python3 image_url_filter.py products_classified.csv
  python3 image_url_filter.py products_classified.csv --output my_output.csv
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path
from typing import Tuple, List

import pandas as pd


class ImageURLFilter:
    """图片URL筛选器"""
    
    # ========================================
    # 非睫毛产品关键词（URL或标题中出现则排除）
    # ========================================
    NON_LASH_KEYWORDS = [
        # 服装类
        'hoodie', 'sweater', 'shirt', 't-shirt', 'tshirt', 'jacket', 'coat',
        'dress', 'pants', 'jeans', 'skirt', 'clothes', 'clothing', 'apparel',
        '卫衣', '外套', '衬衫', '裤子', '裙子', '服装',
        
        # 指甲类
        'nail', 'nails', 'manicure', 'pedicure', 'nail-art', 'nail_art',
        'press-on', 'presson', 'gel-nail', 'acrylic-nail',
        '指甲', '美甲', '甲片', '指甲油',
        
        # 其他美妆但非睫毛
        'lipstick', 'lip-gloss', 'lipgloss', 'foundation', 'concealer',
        'eyeshadow', 'blush', 'mascara-wand', 'mascara-brush',
        '口红', '唇膏', '粉底', '眼影', '腮红',
        
        # 头发类
        'hair-extension', 'hair_extension', 'wig', 'hairpiece', 'hair-piece',
        'weave', 'hair-weave', 'ponytail', 'braid',
        '假发', '发片', '接发', '发套',
        
        # 配饰类
        'jewelry', 'earring', 'necklace', 'bracelet', 'ring', 'accessory',
        '耳环', '项链', '手链', '戒指', '饰品',
        
        # 工具类（非睫毛产品本身）
        'tweezer', 'scissors', 'brush-cleaner', 'storage-box', 'organizer',
        '镊子', '剪刀', '收纳盒',
        
        # 其他
        'gift-card', 'giftcard', 'voucher', 'subscription',
        '礼品卡', '订阅',
    ]
    
    # ========================================
    # 组合套装关键词（可能包含多个产品）
    # 注意：collection, mixed 等词在睫毛产品中常见，不作为套装判断
    # ========================================
    COMBO_KEYWORDS = [
        # 明确的套装/组合（需要严格匹配）
        'bundle', 'combo', 'variety-pack', 'variety_pack', 
        'sampler', 'sampler-pack', 'sampler_pack',
        'starter-kit', 'starter_kit', 'beginner-kit', 'beginner_kit',
        'gift-box', 'gift_box', 'giftbox',  # 礼盒通常是多产品
        '套装', '组合装', '套餐', '礼盒', '大礼包',
        
        # 数量词（10对以上可能是多产品套装图）
        '10-pair', '10pair', '10-pack', '10pack', '10pcs',
        '12-pair', '12pair', '12-pack', '12pack', '12pcs',
        '15-pair', '15pair', '15-pack', '15pack', '15pcs',
        '20-pair', '20pair', '20-pack', '20pack', '20pcs',
        '25-pair', '25pair', '25-pack', '25pack', '25pcs',
        '30-pair', '30pair', '30-pack', '30pack', '30pcs',
        '50-pair', '50pair', '50-pack', '50pack', '50pcs',
        '100-pair', '100pair', '100-pack', '100pack', '100pcs',
    ]
    
    # 不作为套装判断的词（常见于单品名称）
    # collection - 系列名如 "Destination Collection"
    # mixed - 长度混合如 "Mixed 8-15mm"
    # set - 太常见，如 "lash set" 可能只是单对
    # assorted - 可能指颜色/款式，不一定是多产品
    
    # ========================================
    # 白名单关键词（即使匹配到上面的，也保留）
    # ========================================
    WHITELIST_KEYWORDS = [
        # 确定是睫毛的
        'lash', 'lashes', 'eyelash', 'eyelashes', 'falsies',
        'mink', 'silk', 'faux', '3d-lash', '5d-lash',
        '睫毛', '假睫毛', '眼睫毛',
        
        # 嫁接睫毛
        'extension', 'cluster', 'individual', 'segment',
        '嫁接', '单束', '分段',
    ]
    
    def __init__(self, strict_combo: bool = False):
        """
        初始化筛选器
        
        Args:
            strict_combo: 如果True，严格过滤所有套装；False则只过滤大套装
        """
        self.strict_combo = strict_combo
        
        # 预编译正则
        self.non_lash_pattern = self._build_pattern(self.NON_LASH_KEYWORDS)
        self.combo_pattern = self._build_pattern(self.COMBO_KEYWORDS)
        self.whitelist_pattern = self._build_pattern(self.WHITELIST_KEYWORDS)
    
    def _build_pattern(self, keywords: List[str]) -> re.Pattern:
        """构建正则表达式"""
        escaped = [re.escape(k.lower()) for k in keywords]
        pattern = r'\b(' + '|'.join(escaped) + r')\b'
        return re.compile(pattern, re.IGNORECASE)
    
    def _normalize_text(self, text: str) -> str:
        """标准化文本"""
        if not text or not isinstance(text, str):
            return ""
        # 转小写，替换常见分隔符
        text = text.lower()
        text = re.sub(r'[-_/\\]', ' ', text)
        return text
    
    def check_non_lash(self, url: str, title: str, tags: str = "") -> Tuple[bool, str]:
        """
        检查是否是非睫毛产品
        
        Returns:
            (是否排除, 原因)
        """
        combined = f"{url} {title} {tags}"
        combined = self._normalize_text(combined)
        
        # 先检查白名单
        if self.whitelist_pattern.search(combined):
            # 有白名单关键词，再检查是否有非睫毛关键词
            match = self.non_lash_pattern.search(combined)
            if match:
                # 有非睫毛关键词，但也有白名单，需要进一步判断
                # 如果标题明确包含 lash/睫毛，则保留
                title_norm = self._normalize_text(title)
                if self.whitelist_pattern.search(title_norm):
                    return False, ""
                else:
                    return True, f"非睫毛产品: {match.group()}"
            return False, ""
        
        # 没有白名单关键词，检查非睫毛关键词
        match = self.non_lash_pattern.search(combined)
        if match:
            return True, f"非睫毛产品: {match.group()}"
        
        return False, ""
    
    def check_combo(self, url: str, title: str, tags: str = "") -> Tuple[bool, str]:
        """
        检查是否是组合套装
        
        Returns:
            (是否排除, 原因)
        """
        combined = f"{url} {title} {tags}"
        combined = self._normalize_text(combined)
        
        match = self.combo_pattern.search(combined)
        if match:
            matched_keyword = match.group()
            
            # 如果不是严格模式，只过滤大套装（10对以上）
            if not self.strict_combo:
                # 检查是否是数量词
                if re.search(r'\d+', matched_keyword):
                    # 提取数量
                    num = int(re.search(r'\d+', matched_keyword).group())
                    if num >= 10:
                        return True, f"大套装({num}对以上): {matched_keyword}"
                    else:
                        return False, ""
                # 非数量词的套装关键词，如 bundle, collection 等
                # 默认过滤
                return True, f"组合套装: {matched_keyword}"
            else:
                return True, f"组合套装: {matched_keyword}"
        
        return False, ""
    
    def filter_row(self, row: dict) -> Tuple[bool, str]:
        """
        筛选单行数据
        
        Returns:
            (是否保留, 排除原因)
        """
        url = str(row.get('产品图片', '') or row.get('image_url', ''))
        title = str(row.get('产品标题', '') or row.get('title', ''))
        tags = str(row.get('标签', '') or row.get('tags', ''))
        product_url = str(row.get('产品链接', '') or row.get('product_url', ''))
        
        # 合并URL检查
        all_urls = f"{url} {product_url}"
        
        # 检查非睫毛产品
        is_non_lash, reason = self.check_non_lash(all_urls, title, tags)
        if is_non_lash:
            return False, reason
        
        # 检查组合套装
        is_combo, reason = self.check_combo(all_urls, title, tags)
        if is_combo:
            return False, reason
        
        return True, ""


def main():
    parser = argparse.ArgumentParser(
        description="图片URL筛选器 - 过滤组合套装和非睫毛产品",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python3 image_url_filter.py products_classified.csv
  python3 image_url_filter.py products_classified.csv --output filtered.csv
  python3 image_url_filter.py products_classified.csv --strict-combo

过滤规则:
  1. 非睫毛产品: 卫衣、指甲、头发、配饰等
  2. 组合套装: bundle, collection, 10-pack 等（默认只过滤10对以上）

输出:
  - 过滤后的 CSV 文件
  - 被过滤的产品列表（用于检查）
        """
    )
    
    parser.add_argument("csv_file", help="输入 CSV 文件路径")
    parser.add_argument("--output", default="products_filtered_images.csv",
                       help="输出 CSV 文件名（默认: products_filtered_images.csv）")
    parser.add_argument("--strict-combo", action="store_true",
                       help="严格过滤所有套装（默认只过滤10对以上）")
    parser.add_argument("--export-excluded", default="products_excluded.csv",
                       help="导出被排除的产品（默认: products_excluded.csv）")
    
    args = parser.parse_args()
    
    csv_path = Path(args.csv_file)
    if not csv_path.exists():
        raise SystemExit(f"❌ 找不到 CSV: {csv_path}")
    
    output_path = Path(args.output)
    excluded_path = Path(args.export_excluded)
    
    print(f"\n{'='*80}")
    print(f"🎀 UniBeauty 图片URL筛选器 v1.0")
    print(f"{'='*80}\n")
    
    # 读取 CSV
    print(f"📖 读取 CSV: {csv_path}")
    df = pd.read_csv(csv_path, encoding='utf-8').fillna('')
    total = len(df)
    print(f"   ✓ 共 {total} 个产品\n")
    
    # 初始化筛选器
    filter_obj = ImageURLFilter(strict_combo=args.strict_combo)
    
    print(f"🔍 开始筛选...")
    print(f"   严格套装模式: {'是' if args.strict_combo else '否（只过滤10对以上）'}\n")
    
    # 筛选
    keep_rows = []
    excluded_rows = []
    
    non_lash_count = 0
    combo_count = 0
    
    for idx, row in df.iterrows():
        if idx > 0 and idx % 1000 == 0:
            print(f"   进度: {idx}/{total}")
        
        row_dict = row.to_dict()
        keep, reason = filter_obj.filter_row(row_dict)
        
        if keep:
            keep_rows.append(row_dict)
        else:
            row_dict['排除原因'] = reason
            excluded_rows.append(row_dict)
            
            if '非睫毛' in reason:
                non_lash_count += 1
            elif '套装' in reason:
                combo_count += 1
    
    print(f"   ✓ 筛选完成\n")
    
    # 保存结果
    keep_df = pd.DataFrame(keep_rows)
    keep_df.to_csv(output_path, index=False, encoding='utf-8')
    print(f"💾 保存筛选结果: {output_path}")
    print(f"   ✓ 保留 {len(keep_rows)} 个产品\n")
    
    # 保存被排除的
    if excluded_rows:
        excluded_df = pd.DataFrame(excluded_rows)
        excluded_df.to_csv(excluded_path, index=False, encoding='utf-8')
        print(f"💾 保存排除列表: {excluded_path}")
        print(f"   ✓ 排除 {len(excluded_rows)} 个产品\n")
    
    # 统计
    print(f"{'='*80}")
    print(f"📊 筛选统计")
    print(f"{'='*80}\n")
    
    print(f"   原始产品数:       {total:6d}")
    print(f"   保留产品数:       {len(keep_rows):6d}  ({len(keep_rows)/total*100:.1f}%)")
    print(f"   排除产品数:       {len(excluded_rows):6d}  ({len(excluded_rows)/total*100:.1f}%)")
    print(f"")
    print(f"   排除明细:")
    print(f"     - 非睫毛产品:   {non_lash_count:6d}")
    print(f"     - 组合套装:     {combo_count:6d}")
    print(f"")
    
    print(f"{'='*80}")
    print(f"✅ 筛选完成")
    print(f"{'='*80}\n")
    
    print(f"📁 输出文件:")
    print(f"   - {output_path}")
    if excluded_rows:
        print(f"   - {excluded_path}（被排除的产品，可检查）")
    print(f"")
    
    print(f"🎯 下一步:")
    print(f"   使用 {output_path} 进行后续处理（高级筛选、抠图等）")
    print(f"")


if __name__ == "__main__":
    main()
