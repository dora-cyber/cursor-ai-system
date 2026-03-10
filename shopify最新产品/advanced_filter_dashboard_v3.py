#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
🎀 UniBeauty 高级筛选面板 v3.0

================================================================================
v3.0 新增功能（图片URL预筛选）
================================================================================

【自动预筛选】
  ✓ 非睫毛产品自动过滤（卫衣、指甲、头发、配饰等）
  ✓ 组合套装自动过滤（10对以上的大套装）
  ✓ 导出被过滤产品列表（可检查）

================================================================================
核心功能：
================================================================================

【批量操作】
  ✓ 全选当前页 / 取消当前页
  ✓ 一键删除当前页所有产品
  ✓ 按品牌批量删除（可撤回）

【撤销功能】
  ✓ 完整操作历史记录
  ✓ Ctrl+Z 撤销上一步
  ✓ 撤销栈显示最近操作

【自定义标签】
  ✓ 批量修改系统自动标签
  ✓ 选中多个产品 → 一键改标签
  ✓ 自定义标签输入

【品牌管理】
  ✓ 给品牌添加备注（适合电商/线下等）
  ✓ 一键删除整个品牌（可撤回）
  ✓ 品牌级别筛选

【导出功能】
  ✓ CSV 包含调整后的标签
  ✓ 包含预期的图片路径（processed_images/品牌_产品ID_索引.png）
  ✓ 包含品牌备注

================================================================================
使用方式：
================================================================================

  # 基本用法（自动预筛选）
  python3 advanced_filter_dashboard_v3.py products_classified.csv

  # 跳过预筛选（保留所有产品）
  python3 advanced_filter_dashboard_v3.py products_classified.csv --no-prefilter

  # 严格套装过滤（所有套装都过滤，不仅仅是10对以上）
  python3 advanced_filter_dashboard_v3.py products_classified.csv --strict-combo

输出：
  - products_advanced_filter.html（高级筛选面板）
  - products_prefiltered_excluded.csv（被预筛选过滤的产品）
  - 用户操作后导出：products_final_filtered.csv

================================================================================
"""

import pandas as pd
import json
import argparse
import re
from pathlib import Path
from datetime import datetime
import hashlib
from typing import Tuple, List


# ================================================================================
# 图片URL筛选器
# ================================================================================

class ImageURLFilter:
    """图片URL筛选器 - 过滤非睫毛产品和组合套装"""
    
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
        'press-on nail', 'presson nail', 'gel-nail', 'acrylic-nail',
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
        'tweezer-only', 'scissors-only', 'brush-cleaner', 'storage-box', 'organizer',
        '镊子套装', '剪刀套装', '收纳盒',
        
        # 包装/展示类（box、screen 等排除）
        'box', 'gift-box', 'giftbox', 'screen', 'screens', 'display', 'monitor',
        'television', 'projector', 'frame', 'packaging',
        
        # 眉毛类（非睫毛）- 全部排除
        'eyebrow', 'brow', 'brow pencil', 'brow gel', 'brow kit', 'brow pomade', 'brow powder',
        'brow tint', 'brow serum', 'eyebrow pencil', 'eyebrow gel', 'eyebrow kit',
        '眉笔', '眉粉', '眉胶', '眉毛', '眉膏', '眉蜡',
        
        # 护肤类 - 全部排除
        'skincare', 'skin care', 'skin-care', 'moisturizer', 'moisturiser', 'cleanser', 'toner',
        '护肤', '保养', '洗面奶', '爽肤水', '乳液', '面霜', '润肤',
        
        # 精华 / 油类 - 全部排除
        'essence', 'serum', '精华', '精华液', 'facial oil', 'face oil', 'brow oil', 'eyebrow oil',
        'skin oil', 'body oil', '护肤油', '精华油', '精油',
        
        # 其他
        'gift-card', 'giftcard', 'voucher', 'subscription',
        '礼品卡', '订阅',
        
        # 胶/工具/唇/镜/套装等（你指定的一批）
        'eyeliner', 'brush', 'mascara', 'gift card', 'glow lipsticks', 'lip gloss',
        'mirror', 'cream bag', 'rose gold glos', 'salon stockist kit', 'stockist kit',
        '20 unit', 'grip liner', 'lash adhesive', 'lash comb',
        'contour', 'wrap', 'pencil', 'pen', 'lip liner', 'spoolie', 'spoolies',
    ]
    
    # 优先排除：含 lash 但实为工具/护肤品/睫毛膏，命中即排除（不看白名单）
    OVERRIDE_EXCLUDE_KEYWORDS = [
        'lash curler', 'lash applicator', 'bonding glue',
        'pro lash curler', 'lash adhesive', 'grip liner',
        'lash spoolies', 'lash spoolie',
        'mascara', 'lash serum', 'lash growth', 'revitalash',
        'lash enhancing', 'lash booster', 'tubing mascara',
        '睫毛膏', '睫毛精华', '睫毛增长',
    ]
    
    # ========================================
    # 组合套装关键词（可能包含多个产品）
    # ========================================
    COMBO_KEYWORDS = [
        # 明确的套装/组合
        'bundle', 'combo', 'variety-pack', 'variety_pack', 
        'sampler', 'sampler-pack', 'sampler_pack',
        'starter-kit', 'starter_kit', 'beginner-kit', 'beginner_kit',
        'gift-box', 'gift_box', 'giftbox',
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
    
    # ========================================
    # 白名单关键词（即使匹配到上面的，也保留）
    # ========================================
    WHITELIST_KEYWORDS = [
        # 确定是睫毛的
        'lash', 'lashes', 'eyelash', 'eyelashes', 'falsies',
        'mink', 'silk', 'faux mink', '3d-lash', '5d-lash',
        '睫毛', '假睫毛', '眼睫毛',
        
        # 嫁接睫毛
        'extension', 'cluster', 'individual', 'segment',
        '嫁接', '单束', '分段',
    ]
    
    def __init__(self, strict_combo: bool = False):
        """
        初始化筛选器
        
        Args:
            strict_combo: 如果True，严格过滤所有套装；False则只过滤大套装（10对以上）
        """
        self.strict_combo = strict_combo
        
        # 预编译正则
        self.non_lash_pattern = self._build_pattern(self.NON_LASH_KEYWORDS)
        self.override_exclude_pattern = self._build_pattern(self.OVERRIDE_EXCLUDE_KEYWORDS)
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
        text = text.lower()
        text = re.sub(r'[-_/\\]', ' ', text)
        return text
    
    def check_non_lash(self, url: str, title: str, tags: str = "") -> Tuple[bool, str]:
        """
        检查是否是非睫毛产品。
        
        核心逻辑：假睫毛是【包含】选项 —— 必须包含 lash/睫毛 等关键词才保留。
        仅排除非睫毛不够：毛刷、眉笔、眼影等无 lash 关键词，会误保留。
        
        Returns:
            (是否排除, 原因)
        """
        combined = f"{url} {title} {tags}"
        combined = self._normalize_text(combined)
        
        # 1. 优先排除：胶/镊/工具等（含 lash 也排除）
        match_override = self.override_exclude_pattern.search(combined)
        if match_override:
            return True, f"非睫毛产品: {match_override.group()}"
        
        # 2. 必须包含假睫毛关键词（lash/eyelash/睫毛等）才保留
        if not self.whitelist_pattern.search(combined):
            return True, "无假睫毛相关关键词(需含lash/eyelash/睫毛等)"
        
        # 3. 有白名单关键词，再检查是否有非睫毛关键词
        match = self.non_lash_pattern.search(combined)
        if match:
            # 有非睫毛关键词，需进一步判断：标题明确含 lash/睫毛 则保留
            title_norm = self._normalize_text(title)
            if self.whitelist_pattern.search(title_norm):
                return False, ""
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
                # 非数量词的套装关键词，如 bundle, gift-box 等
                return True, f"组合套装: {matched_keyword}"
            else:
                return True, f"组合套装: {matched_keyword}"
        
        return False, ""
    
    def _get_image_url_from_dict(self, row: dict) -> str:
        """从 dict 行取图片 URL，无则返回空。"""
        for col in ['产品图片', '图片URL', 'image_url', 'img_url']:
            val = row.get(col, '')
            if val is None:
                continue
            s = str(val).strip()
            if s and s.lower() not in ('nan', 'none', 'null') and (s.startswith('http://') or s.startswith('https://')):
                return s
        return ''

    def filter_row(self, row: dict) -> Tuple[bool, str]:
        """
        筛选单行数据。第一性：必须有图片；再检查非睫毛/套装。
        
        Returns:
            (是否保留, 排除原因)
        """
        img_url = self._get_image_url_from_dict(row)
        if not img_url:
            return False, "无图片"

        url = str(row.get('产品图片', '') or row.get('图片URL', '') or row.get('image_url', ''))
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


# ================================================================================
# 辅助函数
# ================================================================================

def get_image_url_from_row(row: pd.Series, columns: list = None) -> str:
    """
    从一行数据中解析出图片 URL，兼容多种列名和空值。
    优先：产品图片、图片URL、image_url、img_url，再尝试名称含「图」「url」的列。
    """
    if columns is None:
        columns = ['产品图片', '图片URL', 'image_url', 'img_url', 'Image URL', '图片']
    for col in columns:
        try:
            val = row.get(col, '')
            if val is None or (isinstance(val, float) and pd.isna(val)):
                continue
            s = str(val).strip()
            if not s or s.lower() in ('nan', 'none', 'null'):
                continue
            if s.startswith('http://') or s.startswith('https://'):
                return s
        except Exception:
            continue
    # 尝试任意列名包含「图」且值像 URL 的列
    for col in row.index:
        if '图' not in str(col) and 'url' not in str(col).lower():
            continue
        try:
            val = row.get(col, '')
            if val is None or (isinstance(val, float) and pd.isna(val)):
                continue
            s = str(val).strip()
            if s and s.lower() not in ('nan', 'none', 'null') and (s.startswith('http://') or s.startswith('https://')):
                return s
        except Exception:
            continue
    return ''


def generate_image_path(brand: str, product_id: str, image_index: int = 1) -> str:
    """
    生成预期的处理后图片路径
    
    格式：processed_images/品牌_产品ID_索引.png
    """
    brand_clean = str(brand).strip().lower().replace(' ', '_')
    product_id_clean = str(product_id).strip()
    return f"processed_images/{brand_clean}_{product_id_clean}_{image_index}.png"


def extract_product_id_from_url(url: str) -> str:
    """
    从产品链接提取产品 ID
    """
    if not url:
        return ""
    
    # 尝试从 URL 中提取 handle
    parts = str(url).strip().split('/')
    for i, part in enumerate(parts):
        if part == 'products' and i + 1 < len(parts):
            return parts[i + 1].split('?')[0]
    
    return hashlib.md5(url.encode()).hexdigest()[:12]


def prefilter_products(df: pd.DataFrame, strict_combo: bool = False) -> Tuple[pd.DataFrame, pd.DataFrame, dict]:
    """
    预筛选产品，过滤非睫毛产品和组合套装
    
    Returns:
        (保留的DataFrame, 被排除的DataFrame, 统计字典)
    """
    filter_obj = ImageURLFilter(strict_combo=strict_combo)
    
    keep_rows = []
    excluded_rows = []
    
    no_image_count = 0
    non_lash_count = 0
    combo_count = 0
    
    for idx, row in df.iterrows():
        row_dict = row.to_dict()
        keep, reason = filter_obj.filter_row(row_dict)
        
        if keep:
            keep_rows.append(row_dict)
        else:
            row_dict['预筛选排除原因'] = reason
            excluded_rows.append(row_dict)
            
            if reason == '无图片':
                no_image_count += 1
            elif '非睫毛' in reason:
                non_lash_count += 1
            elif '套装' in reason:
                combo_count += 1
    
    keep_df = pd.DataFrame(keep_rows) if keep_rows else pd.DataFrame()
    excluded_df = pd.DataFrame(excluded_rows) if excluded_rows else pd.DataFrame()
    
    stats = {
        'total': len(df),
        'kept': len(keep_rows),
        'excluded': len(excluded_rows),
        'no_image': no_image_count,
        'non_lash': non_lash_count,
        'combo': combo_count,
    }
    
    return keep_df, excluded_df, stats


# ================================================================================
# 主函数
# ================================================================================

def generate_dashboard(csv_path: Path, output_path: Path = None, 
                       no_prefilter: bool = False, strict_combo: bool = False):
    """
    生成高级筛选面板
    """
    
    if output_path is None:
        output_path = Path("products_advanced_filter.html")
    
    print(f"\n{'='*80}")
    print(f"🎀 UniBeauty 高级筛选面板 v3.0")
    print(f"{'='*80}\n")
    
    # 读取 CSV
    print(f"📖 读取 CSV: {csv_path}")
    df = pd.read_csv(csv_path, encoding='utf-8-sig', on_bad_lines='skip').fillna('')
    original_total = len(df)
    print(f"   ✓ 共 {original_total} 条记录\n")
    
    # 1) 按产品链接去重：一个 URL 只保留一条
    dedupe_cols = ['产品链接'] if '产品链接' in df.columns else (['品牌', 'Handle'] if 'Handle' in df.columns else None)
    if dedupe_cols:
        before_dedup = len(df)
        df = df.drop_duplicates(subset=dedupe_cols, keep='first')
        dup_removed = before_dedup - len(df)
        if dup_removed:
            print(f"🔗 按产品链接去重: 移除 {dup_removed} 条重复，保留 {len(df)} 条\n")
    
    # 2) 无图产品一律剔除（第一性：必须有图才展示）
    before_noimg = len(df)
    df = df[df.apply(lambda row: bool(get_image_url_from_row(row)), axis=1)]
    noimg_removed = before_noimg - len(df)
    if noimg_removed:
        print(f"🖼️ 无图剔除: 移除 {noimg_removed} 条无图记录，保留 {len(df)} 条\n")
    
    if len(df) == 0:
        print("❌ 去重与无图过滤后没有剩余产品！")
        return None
    
    df = df.reset_index(drop=True)
    
    # 预筛选
    excluded_df = None
    prefilter_stats = None
    
    if not no_prefilter:
        print(f"🔍 预筛选（过滤非睫毛产品和组合套装）...")
        print(f"   严格套装模式: {'是' if strict_combo else '否（只过滤10对以上）'}")
        
        df, excluded_df, prefilter_stats = prefilter_products(df, strict_combo=strict_combo)
        
        print(f"   ✓ 预筛选完成")
        print(f"     - 保留: {prefilter_stats['kept']} 个产品")
        print(f"     - 排除: {prefilter_stats['excluded']} 个产品")
        print(f"       · 无图片: {prefilter_stats.get('no_image', 0)}")
        print(f"       · 非睫毛产品: {prefilter_stats['non_lash']}")
        print(f"       · 组合套装: {prefilter_stats['combo']}")
        print()
        
        # 保存被排除的产品
        if excluded_df is not None and len(excluded_df) > 0:
            excluded_path = Path("products_prefiltered_excluded.csv")
            excluded_df.to_csv(excluded_path, index=False, encoding='utf-8')
            print(f"💾 被排除产品已保存: {excluded_path}")
        # 保存仅假睫毛产品（保留的）
        kept_path = Path("澳新_仅假睫毛产品.csv")
        df.to_csv(kept_path, index=False, encoding='utf-8-sig')
        print(f"💾 仅假睫毛产品已保存: {kept_path}  共 {len(df)} 条\n")
    else:
        print(f"⏩ 跳过预筛选（--no-prefilter）\n")
    
    total = len(df)
    
    if total == 0:
        print("❌ 预筛选后没有剩余产品！")
        return None
    
    # 构建产品数据
    print(f"🔧 构建产品数据...")
    products = []
    
    for idx, row in df.iterrows():
        # 提取产品 ID
        product_url = str(row.get('产品链接', '')).strip()
        product_id = extract_product_id_from_url(product_url)
        brand = str(row.get('品牌', '')).strip()
        
        # 生成预期图片路径
        expected_image_path = generate_image_path(brand, product_id, 1)
        
        products.append({
            'idx': idx,
            'brand': brand,
            'title': str(row.get('产品标题', '')).strip(),
            'tech': str(row.get('技术分类', '')).strip(),
            'style': str(row.get('风格分类', '')).strip(),
            'price': str(row.get('价格', '')).strip(),
            'currency': str(row.get('货币', 'USD')).strip(),
            'img_url': get_image_url_from_row(row),
            'product_url': product_url,
            'created': str(row.get('创建时间', '')).strip()[:10],
            'product_id': product_id,
            'expected_image_path': expected_image_path,
            'auto_tags': str(row.get('auto_tags', '')).strip() or str(row.get('技术分类', '')).strip(),
            'category_tag': str(row.get('category_tag', '')).strip(),
            'popularity_tag': str(row.get('popularity_tag', '')).strip(),
        })
    
    print(f"   ✓ 完成\n")
    
    # 统计品牌
    brands = {}
    for p in products:
        b = p['brand']
        if b not in brands:
            brands[b] = 0
        brands[b] += 1
    
    # 统计技术分类
    tech_categories = {}
    for p in products:
        t = p['tech'] or '未分类'
        if t not in tech_categories:
            tech_categories[t] = 0
        tech_categories[t] += 1
    
    # 将原始 CSV 数据转为 JSON
    csv_data = df.to_dict('records')
    
    # 预筛选信息（用于在面板中显示）
    prefilter_info = ""
    if prefilter_stats:
        prefilter_info = f"预筛选: 原始{prefilter_stats['total']}个 → 保留{prefilter_stats['kept']}个（排除{prefilter_stats['excluded']}个）"
    
    # 生成 HTML
    html_content = f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>🎀 UniBeauty 高级筛选面板 v3.0</title>
    <link href="https://fonts.googleapis.com/css2?family=Noto+Sans+SC:wght@300;400;500;700&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet">
    <style>
        :root {{
            --bg-dark: #0f0f14;
            --bg-card: #1a1a24;
            --bg-hover: #252532;
            --accent: #ff6b9d;
            --accent-light: #ff8fb3;
            --accent-dark: #d44d7a;
            --success: #4ade80;
            --warning: #fbbf24;
            --danger: #f87171;
            --text: #e8e8ed;
            --text-muted: #9898a8;
            --border: #2a2a3a;
            --shadow: 0 4px 20px rgba(0,0,0,0.4);
        }}
        
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}
        
        body {{
            background: var(--bg-dark);
            color: var(--text);
            font-family: 'Noto Sans SC', -apple-system, BlinkMacSystemFont, sans-serif;
            min-height: 100vh;
            line-height: 1.6;
        }}
        
        /* 顶部导航 */
        .navbar {{
            background: linear-gradient(135deg, var(--bg-card) 0%, #1e1e2e 100%);
            border-bottom: 1px solid var(--border);
            padding: 16px 24px;
            position: sticky;
            top: 0;
            z-index: 1000;
            box-shadow: var(--shadow);
        }}
        
        .navbar-content {{
            max-width: 1800px;
            margin: 0 auto;
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 16px;
        }}
        
        .logo {{
            font-size: 24px;
            font-weight: 700;
            background: linear-gradient(135deg, var(--accent) 0%, #a855f7 100%);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
        }}
        
        .prefilter-info {{
            font-size: 12px;
            color: var(--text-muted);
            background: var(--bg-dark);
            padding: 4px 12px;
            border-radius: 12px;
            margin-left: 12px;
        }}
        
        .stats-bar {{
            display: flex;
            gap: 24px;
            flex-wrap: wrap;
        }}
        
        .stat-item {{
            display: flex;
            align-items: center;
            gap: 8px;
            font-size: 14px;
        }}
        
        .stat-label {{
            color: var(--text-muted);
        }}
        
        .stat-value {{
            font-weight: 700;
            font-family: 'JetBrains Mono', monospace;
        }}
        
        .stat-value.danger {{
            color: var(--danger);
        }}
        
        .stat-value.success {{
            color: var(--success);
        }}
        
        .stat-value.warning {{
            color: var(--warning);
        }}
        
        /* 主内容区 */
        .main-container {{
            display: flex;
            max-width: 1800px;
            margin: 0 auto;
            min-height: calc(100vh - 72px);
        }}
        
        /* 左侧边栏 */
        .sidebar {{
            width: 280px;
            background: var(--bg-card);
            border-right: 1px solid var(--border);
            padding: 20px;
            overflow-y: auto;
            position: sticky;
            top: 72px;
            height: calc(100vh - 72px);
        }}
        
        .sidebar-section {{
            margin-bottom: 24px;
        }}
        
        .sidebar-title {{
            font-size: 12px;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 1px;
            color: var(--text-muted);
            margin-bottom: 12px;
            display: flex;
            align-items: center;
            gap: 8px;
        }}
        
        .sidebar-title::before {{
            content: '';
            display: block;
            width: 3px;
            height: 16px;
            background: var(--accent);
            border-radius: 2px;
        }}
        
        /* 搜索框 */
        .search-box {{
            position: relative;
            margin-bottom: 16px;
        }}
        
        .search-box input {{
            width: 100%;
            padding: 12px 16px 12px 40px;
            background: var(--bg-dark);
            border: 1px solid var(--border);
            border-radius: 8px;
            color: var(--text);
            font-size: 14px;
            transition: all 0.2s;
        }}
        
        .search-box input:focus {{
            outline: none;
            border-color: var(--accent);
            box-shadow: 0 0 0 3px rgba(255, 107, 157, 0.1);
        }}
        
        .search-box::before {{
            content: '🔍';
            position: absolute;
            left: 14px;
            top: 50%;
            transform: translateY(-50%);
            font-size: 14px;
        }}
        
        /* 下拉选择 */
        .filter-select {{
            width: 100%;
            padding: 10px 12px;
            background: var(--bg-dark);
            border: 1px solid var(--border);
            border-radius: 8px;
            color: var(--text);
            font-size: 14px;
            cursor: pointer;
            margin-bottom: 12px;
        }}
        
        .filter-select:focus {{
            outline: none;
            border-color: var(--accent);
        }}
        
        /* 品牌列表 */
        .brand-list {{
            max-height: 300px;
            overflow-y: auto;
        }}
        
        .brand-item {{
            display: flex;
            align-items: center;
            justify-content: space-between;
            padding: 8px 12px;
            margin-bottom: 4px;
            background: var(--bg-dark);
            border-radius: 6px;
            cursor: pointer;
            transition: all 0.2s;
            font-size: 13px;
        }}
        
        .brand-item:hover {{
            background: var(--bg-hover);
        }}
        
        .brand-item.active {{
            background: rgba(255, 107, 157, 0.2);
            border: 1px solid var(--accent);
        }}
        
        .brand-item .count {{
            background: var(--bg-hover);
            padding: 2px 8px;
            border-radius: 10px;
            font-size: 11px;
            font-family: 'JetBrains Mono', monospace;
        }}
        
        /* 技术分类筛选 */
        .tech-filter {{
            display: flex;
            flex-wrap: wrap;
            gap: 6px;
        }}
        
        .tech-tag {{
            padding: 6px 12px;
            background: var(--bg-dark);
            border: 1px solid var(--border);
            border-radius: 20px;
            font-size: 12px;
            cursor: pointer;
            transition: all 0.2s;
        }}
        
        .tech-tag:hover {{
            border-color: var(--accent);
        }}
        
        .tech-tag.active {{
            background: var(--accent);
            border-color: var(--accent);
            color: white;
        }}
        
        /* 操作历史 */
        .history-list {{
            max-height: 200px;
            overflow-y: auto;
        }}
        
        .history-item {{
            padding: 8px 10px;
            background: var(--bg-dark);
            border-radius: 6px;
            margin-bottom: 4px;
            font-size: 12px;
            display: flex;
            align-items: center;
            gap: 8px;
        }}
        
        .history-item .icon {{
            font-size: 14px;
        }}
        
        .history-item .text {{
            flex: 1;
            color: var(--text-muted);
        }}
        
        /* 右侧内容区 */
        .content {{
            flex: 1;
            padding: 20px;
            overflow-y: auto;
        }}
        
        /* 工具栏 */
        .toolbar {{
            background: var(--bg-card);
            border: 1px solid var(--border);
            border-radius: 12px;
            padding: 16px 20px;
            margin-bottom: 20px;
            display: flex;
            flex-wrap: wrap;
            gap: 12px;
            align-items: center;
        }}
        
        .toolbar-group {{
            display: flex;
            gap: 8px;
            align-items: center;
        }}
        
        .toolbar-divider {{
            width: 1px;
            height: 32px;
            background: var(--border);
            margin: 0 8px;
        }}
        
        .btn {{
            padding: 10px 16px;
            border: none;
            border-radius: 8px;
            font-size: 13px;
            font-weight: 500;
            cursor: pointer;
            transition: all 0.2s;
            display: inline-flex;
            align-items: center;
            gap: 6px;
            font-family: inherit;
        }}
        
        .btn-primary {{
            background: var(--accent);
            color: white;
        }}
        
        .btn-primary:hover {{
            background: var(--accent-light);
            transform: translateY(-1px);
        }}
        
        .btn-secondary {{
            background: var(--bg-hover);
            color: var(--text);
            border: 1px solid var(--border);
        }}
        
        .btn-secondary:hover {{
            background: var(--border);
        }}
        
        .btn-danger {{
            background: var(--danger);
            color: white;
        }}
        
        .btn-danger:hover {{
            background: #ef4444;
        }}
        
        .btn-success {{
            background: var(--success);
            color: #0f0f14;
        }}
        
        .btn-success:hover {{
            background: #22c55e;
        }}
        
        .btn-warning {{
            background: var(--warning);
            color: #0f0f14;
        }}
        
        .btn-warning:hover {{
            background: #f59e0b;
        }}
        
        .btn:disabled {{
            opacity: 0.5;
            cursor: not-allowed;
        }}
        
        .btn-icon {{
            padding: 10px;
        }}
        
        /* 分页 */
        .pagination {{
            display: flex;
            align-items: center;
            gap: 8px;
            margin-left: auto;
        }}
        
        .page-input {{
            width: 60px;
            padding: 8px;
            background: var(--bg-dark);
            border: 1px solid var(--border);
            border-radius: 6px;
            color: var(--text);
            text-align: center;
            font-family: 'JetBrains Mono', monospace;
        }}
        
        .page-info {{
            color: var(--text-muted);
            font-size: 13px;
        }}
        
        /* 产品网格 */
        .products-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
            gap: 16px;
        }}
        
        /* 产品卡片 */
        .product-card {{
            background: var(--bg-card);
            border: 1px solid var(--border);
            border-radius: 12px;
            overflow: hidden;
            transition: all 0.3s;
            position: relative;
        }}
        
        .product-card:hover {{
            border-color: var(--accent);
            transform: translateY(-2px);
            box-shadow: 0 8px 30px rgba(255, 107, 157, 0.15);
        }}
        
        .product-card.selected {{
            border-color: var(--accent);
            background: rgba(255, 107, 157, 0.05);
        }}
        
        .product-card.deleted {{
            opacity: 0.4;
            border-color: var(--danger);
        }}
        
        .product-card.deleted::after {{
            content: '已删除';
            position: absolute;
            top: 50%;
            left: 50%;
            transform: translate(-50%, -50%);
            background: var(--danger);
            color: white;
            padding: 8px 16px;
            border-radius: 20px;
            font-weight: 700;
            z-index: 10;
        }}
        
        .card-checkbox {{
            position: absolute;
            top: 12px;
            left: 12px;
            z-index: 5;
        }}
        
        .card-checkbox input {{
            width: 20px;
            height: 20px;
            cursor: pointer;
            accent-color: var(--accent);
        }}
        
        .card-image {{
            width: 100%;
            height: 200px;
            object-fit: contain;
            background: #fff;
            display: block;
        }}
        
        .card-body {{
            padding: 16px;
        }}
        
        .card-brand {{
            font-size: 11px;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 1px;
            color: var(--accent);
            margin-bottom: 6px;
        }}
        
        .card-title {{
            font-size: 14px;
            font-weight: 500;
            margin-bottom: 10px;
            display: -webkit-box;
            -webkit-line-clamp: 2;
            -webkit-box-orient: vertical;
            overflow: hidden;
            line-height: 1.4;
        }}
        
        .card-tags {{
            display: flex;
            flex-wrap: wrap;
            gap: 6px;
            margin-bottom: 12px;
        }}
        
        .card-tag {{
            padding: 4px 10px;
            border-radius: 12px;
            font-size: 11px;
            font-weight: 500;
        }}
        
        .card-tag.tech {{
            background: rgba(168, 85, 247, 0.2);
            color: #a855f7;
        }}
        
        .card-tag.style {{
            background: rgba(59, 130, 246, 0.2);
            color: #3b82f6;
        }}
        
        .card-tag.custom {{
            background: rgba(255, 107, 157, 0.2);
            color: var(--accent);
        }}
        
        .card-tag.editable {{
            cursor: pointer;
            transition: all 0.2s;
        }}
        
        .card-tag.editable:hover {{
            transform: scale(1.05);
        }}
        
        .card-meta {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            font-size: 12px;
            color: var(--text-muted);
            padding-top: 10px;
            border-top: 1px solid var(--border);
        }}
        
        .card-price {{
            font-weight: 700;
            color: var(--success);
            font-family: 'JetBrains Mono', monospace;
        }}
        
        .card-actions {{
            display: flex;
            gap: 6px;
        }}
        
        .card-btn {{
            padding: 6px 10px;
            background: var(--bg-hover);
            border: none;
            border-radius: 6px;
            color: var(--text);
            font-size: 11px;
            cursor: pointer;
            transition: all 0.2s;
        }}
        
        .card-btn:hover {{
            background: var(--border);
        }}
        
        .card-btn.delete {{
            color: var(--danger);
        }}
        
        .card-btn.delete:hover {{
            background: rgba(248, 113, 113, 0.2);
        }}
        
        /* 模态框 */
        .modal {{
            display: none;
            position: fixed;
            top: 0;
            left: 0;
            width: 100%;
            height: 100%;
            background: rgba(0, 0, 0, 0.8);
            z-index: 2000;
            align-items: center;
            justify-content: center;
        }}
        
        .modal.active {{
            display: flex;
        }}
        
        .modal-content {{
            background: var(--bg-card);
            border: 1px solid var(--border);
            border-radius: 16px;
            width: 90%;
            max-width: 600px;
            max-height: 80vh;
            overflow: auto;
        }}
        
        .modal-header {{
            padding: 20px 24px;
            border-bottom: 1px solid var(--border);
            display: flex;
            justify-content: space-between;
            align-items: center;
        }}
        
        .modal-header h3 {{
            font-size: 18px;
            font-weight: 600;
        }}
        
        .modal-close {{
            background: none;
            border: none;
            color: var(--text-muted);
            font-size: 24px;
            cursor: pointer;
            padding: 4px;
            line-height: 1;
        }}
        
        .modal-close:hover {{
            color: var(--text);
        }}
        
        .modal-body {{
            padding: 24px;
        }}
        
        .modal-footer {{
            padding: 16px 24px;
            border-top: 1px solid var(--border);
            display: flex;
            gap: 12px;
            justify-content: flex-end;
        }}
        
        .form-group {{
            margin-bottom: 20px;
        }}
        
        .form-label {{
            display: block;
            font-size: 13px;
            font-weight: 500;
            margin-bottom: 8px;
            color: var(--text-muted);
        }}
        
        .form-input {{
            width: 100%;
            padding: 12px 16px;
            background: var(--bg-dark);
            border: 1px solid var(--border);
            border-radius: 8px;
            color: var(--text);
            font-size: 14px;
            font-family: inherit;
        }}
        
        .form-input:focus {{
            outline: none;
            border-color: var(--accent);
        }}
        
        .tag-options {{
            display: flex;
            flex-wrap: wrap;
            gap: 8px;
        }}
        
        .tag-option {{
            padding: 8px 16px;
            background: var(--bg-dark);
            border: 1px solid var(--border);
            border-radius: 20px;
            cursor: pointer;
            transition: all 0.2s;
            font-size: 13px;
        }}
        
        .tag-option:hover {{
            border-color: var(--accent);
        }}
        
        .tag-option.selected {{
            background: var(--accent);
            border-color: var(--accent);
            color: white;
        }}
        
        /* 品牌备注 */
        .brand-notes-section {{
            background: var(--bg-dark);
            border-radius: 8px;
            padding: 12px;
            max-height: 200px;
            overflow-y: auto;
        }}
        
        .brand-note-item {{
            display: flex;
            align-items: center;
            justify-content: space-between;
            padding: 8px;
            background: var(--bg-card);
            border-radius: 6px;
            margin-bottom: 6px;
        }}
        
        .brand-note-item .brand-name {{
            font-weight: 600;
            font-size: 13px;
        }}
        
        .brand-note-item .note-text {{
            font-size: 12px;
            color: var(--text-muted);
            margin-left: 8px;
        }}
        
        /* 技术分类列表 */
        .tech-categories-list {{
            background: var(--bg-dark);
            border-radius: 8px;
            padding: 10px;
            max-height: 150px;
            overflow-y: auto;
        }}
        
        /* 快捷键提示 */
        .shortcuts-hint {{
            position: fixed;
            bottom: 20px;
            right: 20px;
            background: var(--bg-card);
            border: 1px solid var(--border);
            border-radius: 12px;
            padding: 16px;
            font-size: 12px;
            z-index: 100;
            box-shadow: var(--shadow);
        }}
        
        .shortcuts-hint h4 {{
            font-size: 11px;
            text-transform: uppercase;
            letter-spacing: 1px;
            color: var(--text-muted);
            margin-bottom: 10px;
        }}
        
        .shortcut-item {{
            display: flex;
            justify-content: space-between;
            gap: 20px;
            margin-bottom: 6px;
        }}
        
        .shortcut-key {{
            background: var(--bg-dark);
            padding: 2px 8px;
            border-radius: 4px;
            font-family: 'JetBrains Mono', monospace;
            font-size: 11px;
        }}
        
        /* Toast 通知 */
        .toast-container {{
            position: fixed;
            top: 90px;
            right: 20px;
            z-index: 3000;
            display: flex;
            flex-direction: column;
            gap: 10px;
        }}
        
        .toast {{
            background: var(--bg-card);
            border: 1px solid var(--border);
            border-radius: 10px;
            padding: 14px 20px;
            display: flex;
            align-items: center;
            gap: 12px;
            box-shadow: var(--shadow);
            animation: slideIn 0.3s ease;
            min-width: 280px;
        }}
        
        @keyframes slideIn {{
            from {{
                transform: translateX(100%);
                opacity: 0;
            }}
            to {{
                transform: translateX(0);
                opacity: 1;
            }}
        }}
        
        .toast.success {{
            border-left: 4px solid var(--success);
        }}
        
        .toast.warning {{
            border-left: 4px solid var(--warning);
        }}
        
        .toast.danger {{
            border-left: 4px solid var(--danger);
        }}
        
        .toast .icon {{
            font-size: 18px;
        }}
        
        .toast .message {{
            flex: 1;
            font-size: 13px;
        }}
        
        /* 滚动条 */
        ::-webkit-scrollbar {{
            width: 8px;
            height: 8px;
        }}
        
        ::-webkit-scrollbar-track {{
            background: var(--bg-dark);
        }}
        
        ::-webkit-scrollbar-thumb {{
            background: var(--border);
            border-radius: 4px;
        }}
        
        ::-webkit-scrollbar-thumb:hover {{
            background: var(--text-muted);
        }}
        
        /* 响应式 */
        @media (max-width: 1200px) {{
            .sidebar {{
                width: 240px;
            }}
        }}
        
        @media (max-width: 900px) {{
            .main-container {{
                flex-direction: column;
            }}
            
            .sidebar {{
                width: 100%;
                height: auto;
                position: relative;
                top: 0;
            }}
        }}
    </style>
</head>
<body>
    <!-- 顶部导航 -->
    <nav class="navbar">
        <div class="navbar-content">
            <div style="display: flex; align-items: center;">
                <div class="logo">🎀 UniBeauty 高级筛选面板 v3.0</div>
                {f'<span class="prefilter-info">{prefilter_info}</span>' if prefilter_info else ''}
            </div>
            <div class="stats-bar">
                <div class="stat-item">
                    <span class="stat-label">总产品</span>
                    <span class="stat-value" id="statTotal">{total}</span>
                </div>
                <div class="stat-item">
                    <span class="stat-label">已选中</span>
                    <span class="stat-value warning" id="statSelected">0</span>
                </div>
                <div class="stat-item">
                    <span class="stat-label">已删除</span>
                    <span class="stat-value danger" id="statDeleted">0</span>
                </div>
                <div class="stat-item">
                    <span class="stat-label">保留</span>
                    <span class="stat-value success" id="statKeep">{total}</span>
                </div>
                <div class="stat-item">
                    <span class="stat-label">已修改标签</span>
                    <span class="stat-value" id="statTagged">0</span>
                </div>
            </div>
        </div>
    </nav>
    
    <div class="main-container">
        <!-- 左侧边栏 -->
        <aside class="sidebar">
            <!-- 搜索 -->
            <div class="sidebar-section">
                <div class="sidebar-title">搜索</div>
                <div class="search-box">
                    <input type="text" id="searchInput" placeholder="搜索产品名称或品牌...">
                </div>
            </div>
            
            <!-- 技术分类筛选 -->
            <div class="sidebar-section">
                <div class="sidebar-title">技术分类</div>
                <div class="tech-filter" id="techFilter">
                    <span class="tech-tag active" data-tech="">全部</span>
                    {' '.join([f'<span class="tech-tag" data-tech="{t}">{t} ({c})</span>' for t, c in sorted(tech_categories.items(), key=lambda x: -x[1])])}
                </div>
            </div>
            
            <!-- 品牌筛选 -->
            <div class="sidebar-section">
                <div class="sidebar-title">品牌筛选</div>
                <select class="filter-select" id="brandSelect">
                    <option value="">全部品牌 ({len(brands)})</option>
                    {' '.join([f'<option value="{b}">{b} ({c})</option>' for b, c in sorted(brands.items(), key=lambda x: -x[1])])}
                </select>
                <div class="brand-list" id="brandList">
                    {' '.join([f'<div class="brand-item" data-brand="{b}"><span>{b}</span><span class="count">{c}</span></div>' for b, c in sorted(brands.items(), key=lambda x: -x[1])[:20]])}
                </div>
            </div>
            
            <!-- 技术分类管理 -->
            <div class="sidebar-section">
                <div class="sidebar-title">技术分类管理</div>
                <button class="btn btn-secondary" onclick="openTechCategoryModal()" style="width: 100%; margin-bottom: 10px;">
                    ➕ 添加/管理技术分类
                </button>
                <div class="tech-categories-list" id="techCategoriesDisplay">
                    <!-- 动态生成 -->
                </div>
            </div>
            
            <!-- 品牌备注 -->
            <div class="sidebar-section">
                <div class="sidebar-title">品牌备注</div>
                <button class="btn btn-secondary" onclick="openBrandNotesModal()" style="width: 100%; margin-bottom: 10px;">
                    📝 管理品牌备注
                </button>
                <div class="brand-notes-section" id="brandNotesDisplay">
                    <div style="color: var(--text-muted); font-size: 12px;">暂无品牌备注</div>
                </div>
            </div>
            
            <!-- 操作历史 -->
            <div class="sidebar-section">
                <div class="sidebar-title">操作历史 <span style="font-size: 10px; color: var(--text-muted);">(Ctrl+Z 撤销)</span></div>
                <div class="history-list" id="historyList">
                    <div class="history-item">
                        <span class="icon">📋</span>
                        <span class="text">等待操作...</span>
                    </div>
                </div>
            </div>
        </aside>
        
        <!-- 主内容区 -->
        <main class="content">
            <!-- 工具栏 -->
            <div class="toolbar">
                <div class="toolbar-group">
                    <button class="btn btn-secondary" onclick="selectAllOnPage()">☑️ 全选当前页</button>
                    <button class="btn btn-secondary" onclick="deselectAllOnPage()">⬜ 取消当前页</button>
                </div>
                
                <div class="toolbar-divider"></div>
                
                <div class="toolbar-group">
                    <button class="btn btn-danger" onclick="deleteSelected()">🗑️ 删除选中</button>
                    <button class="btn btn-danger" onclick="deleteCurrentPage()">🗑️ 删除当前页</button>
                    <button class="btn btn-danger" onclick="deleteBrand()">🏷️ 删除整个品牌</button>
                </div>
                
                <div class="toolbar-divider"></div>
                
                <div class="toolbar-group">
                    <button class="btn btn-warning" onclick="openBatchTagModal()">🏷️ 批量改标签</button>
                    <button class="btn btn-secondary" onclick="undo()" id="undoBtn" disabled>↩️ 撤销</button>
                </div>
                
                <div class="toolbar-divider"></div>
                
                <div class="toolbar-group">
                    <button class="btn btn-success" onclick="exportCSV()">💾 导出全部</button>
                    <button class="btn btn-success" onclick="exportCurrentBrandCSV()" style="margin-left: 6px;">📁 导出当前品牌</button>
                    <button class="btn btn-success" onclick="exportSelectedCSV()" style="margin-left: 6px;">✅ 导出选中项</button>
                    <button class="btn btn-success" onclick="exportSelectedByBrandCSV()" style="margin-left: 6px;">📂 选中项按品牌分文件</button>
                </div>
                
                <!-- 分页 -->
                <div class="pagination">
                    <button class="btn btn-secondary btn-icon" onclick="prevPage()" id="prevBtn">◀</button>
                    <input type="number" class="page-input" id="pageInput" value="1" min="1">
                    <span class="page-info">/ <span id="totalPages">1</span> 页</span>
                    <button class="btn btn-secondary btn-icon" onclick="nextPage()" id="nextBtn">▶</button>
                    <select class="filter-select" id="pageSizeSelect" style="width: 100px; margin-left: 10px;">
                        <option value="20">20/页</option>
                        <option value="50" selected>50/页</option>
                        <option value="100">100/页</option>
                        <option value="200">200/页</option>
                    </select>
                </div>
            </div>
            
            <!-- 产品网格 -->
            <div class="products-grid" id="productsGrid">
                <!-- 动态生成 -->
            </div>
        </main>
    </div>
    
    <!-- 批量修改标签模态框 -->
    <div class="modal" id="batchTagModal">
        <div class="modal-content">
            <div class="modal-header">
                <h3>🏷️ 批量修改标签</h3>
                <button class="modal-close" onclick="closeBatchTagModal()">×</button>
            </div>
            <div class="modal-body">
                <div class="form-group">
                    <label class="form-label">已选中 <span id="batchTagCount">0</span> 个产品</label>
                </div>
                
                <div class="form-group">
                    <label class="form-label">选择技术分类</label>
                    <div class="tag-options" id="batchTagOptions">
                        <!-- 动态生成 -->
                    </div>
                </div>
                
                <div class="form-group">
                    <label class="form-label">或输入自定义标签</label>
                    <input type="text" class="form-input" id="customTagInput" placeholder="输入自定义标签...">
                </div>
            </div>
            <div class="modal-footer">
                <button class="btn btn-secondary" onclick="closeBatchTagModal()">取消</button>
                <button class="btn btn-primary" onclick="applyBatchTag()">应用标签</button>
            </div>
        </div>
    </div>
    
    <!-- 品牌备注模态框 -->
    <div class="modal" id="brandNotesModal">
        <div class="modal-content">
            <div class="modal-header">
                <h3>📝 品牌备注管理</h3>
                <button class="modal-close" onclick="closeBrandNotesModal()">×</button>
            </div>
            <div class="modal-body">
                <div class="form-group">
                    <label class="form-label">选择品牌</label>
                    <select class="form-input" id="brandNoteSelect">
                        <option value="">选择品牌...</option>
                        {' '.join([f'<option value="{b}">{b}</option>' for b in sorted(brands.keys())])}
                    </select>
                </div>
                
                <div class="form-group">
                    <label class="form-label">备注内容</label>
                    <input type="text" class="form-input" id="brandNoteInput" placeholder="例如：适合电商、适合线下、质量一般...">
                </div>
                
                <div class="form-group">
                    <label class="form-label">快速备注</label>
                    <div class="tag-options">
                        <span class="tag-option" onclick="setBrandNote('适合电商')">适合电商</span>
                        <span class="tag-option" onclick="setBrandNote('适合线下')">适合线下</span>
                        <span class="tag-option" onclick="setBrandNote('高端品牌')">高端品牌</span>
                        <span class="tag-option" onclick="setBrandNote('性价比高')">性价比高</span>
                        <span class="tag-option" onclick="setBrandNote('质量一般')">质量一般</span>
                        <span class="tag-option" onclick="setBrandNote('重点关注')">重点关注</span>
                    </div>
                </div>
                
                <div class="form-group">
                    <label class="form-label">已有备注</label>
                    <div id="existingBrandNotes" style="max-height: 200px; overflow-y: auto;">
                        <!-- 动态生成 -->
                    </div>
                </div>
            </div>
            <div class="modal-footer">
                <button class="btn btn-secondary" onclick="closeBrandNotesModal()">关闭</button>
                <button class="btn btn-primary" onclick="saveBrandNote()">保存备注</button>
            </div>
        </div>
    </div>
    
    <!-- 技术分类管理模态框 -->
    <div class="modal" id="techCategoryModal">
        <div class="modal-content">
            <div class="modal-header">
                <h3>🏷️ 技术分类管理</h3>
                <button class="modal-close" onclick="closeTechCategoryModal()">×</button>
            </div>
            <div class="modal-body">
                <div class="form-group">
                    <label class="form-label">添加新的技术分类</label>
                    <div style="display: flex; gap: 10px;">
                        <input type="text" class="form-input" id="newTechCategoryInput" placeholder="输入新的技术分类名称..." style="flex: 1;">
                        <button class="btn btn-primary" onclick="addNewTechCategory()">添加</button>
                    </div>
                </div>
                
                <div class="form-group">
                    <label class="form-label">快速添加常用分类</label>
                    <div class="tag-options" id="quickAddTechTags">
                        <span class="tag-option" onclick="quickAddTech('软磁睫毛')">软磁睫毛</span>
                        <span class="tag-option" onclick="quickAddTech('硬磁睫毛')">硬磁睫毛</span>
                        <span class="tag-option" onclick="quickAddTech('点胶睫毛')">点胶睫毛</span>
                        <span class="tag-option" onclick="quickAddTech('自粘睫毛')">自粘睫毛</span>
                        <span class="tag-option" onclick="quickAddTech('睫毛胶水')">睫毛胶水</span>
                        <span class="tag-option" onclick="quickAddTech('睫毛工具')">睫毛工具</span>
                        <span class="tag-option" onclick="quickAddTech('睫毛夹')">睫毛夹</span>
                        <span class="tag-option" onclick="quickAddTech('眉毛产品')">眉毛产品</span>
                        <span class="tag-option" onclick="quickAddTech('美瞳线')">美瞳线</span>
                        <span class="tag-option" onclick="quickAddTech('卸妆产品')">卸妆产品</span>
                    </div>
                </div>
                
                <div class="form-group">
                    <label class="form-label">当前所有技术分类 <span style="color: var(--text-muted);">(点击可删除自定义分类)</span></label>
                    <div id="allTechCategoriesList" style="max-height: 300px; overflow-y: auto;">
                        <!-- 动态生成 -->
                    </div>
                </div>
            </div>
            <div class="modal-footer">
                <button class="btn btn-secondary" onclick="closeTechCategoryModal()">关闭</button>
            </div>
        </div>
    </div>
    
    <!-- Toast 容器 -->
    <div class="toast-container" id="toastContainer"></div>
    
    <!-- 快捷键提示 -->
    <div class="shortcuts-hint">
        <h4>快捷键</h4>
        <div class="shortcut-item">
            <span>撤销</span>
            <span class="shortcut-key">Ctrl+Z</span>
        </div>
        <div class="shortcut-item">
            <span>全选当前页</span>
            <span class="shortcut-key">Ctrl+A</span>
        </div>
        <div class="shortcut-item">
            <span>删除选中</span>
            <span class="shortcut-key">Delete</span>
        </div>
        <div class="shortcut-item">
            <span>导出CSV</span>
            <span class="shortcut-key">Ctrl+S</span>
        </div>
    </div>
    
    <script>
        // ========================================
        // 数据
        // ========================================
        const allProducts = {json.dumps(products, ensure_ascii=False)};
        const csvData = {json.dumps(csv_data, ensure_ascii=False)};
        
        // 状态
        let deletedIndices = new Set();
        let selectedIndices = new Set();
        let customTags = {{}};  // idx -> [tags]
        let brandNotes = {{}};  // brand -> note
        
        // ========================================
        // 状态持久化（localStorage）
        // 仅在同一产品数量下恢复；重新抓取并生成新 HTML 后产品数变化，会以全新状态打开，不会沿用上次的删除/标签。
        // ========================================
        const STORAGE_KEY = 'unibeauty_dashboard_state';
        let saveStateTimer = null;
        
        function saveState() {{
            try {{
                const payload = {{
                    version: 1,
                    productCount: allProducts.length,
                    deletedIndices: [...deletedIndices],
                    selectedIndices: [...selectedIndices],
                    customTags: {{ ...customTags }},
                    brandNotes: {{ ...brandNotes }}
                }};
                localStorage.setItem(STORAGE_KEY, JSON.stringify(payload));
            }} catch (e) {{}}
        }}
        
        function scheduleSaveState() {{
            if (saveStateTimer) clearTimeout(saveStateTimer);
            saveStateTimer = setTimeout(saveState, 400);
        }}
        
        function loadState() {{
            try {{
                const raw = localStorage.getItem(STORAGE_KEY);
                if (!raw) return false;
                const data = JSON.parse(raw);
                if (data.productCount !== allProducts.length) return false;
                deletedIndices = new Set((data.deletedIndices || []).filter(i => typeof i === 'number' && i >= 0 && i < allProducts.length));
                selectedIndices = new Set((data.selectedIndices || []).filter(i => typeof i === 'number' && i >= 0 && i < allProducts.length));
                customTags = data.customTags && typeof data.customTags === 'object' ? data.customTags : {{}};
                brandNotes = data.brandNotes && typeof data.brandNotes === 'object' ? data.brandNotes : {{}};
                refreshTechFilter();
                updateTechCategoriesDisplay();
                renderProducts();
                updatePagination();
                updateStats();
                showToast('success', '已恢复上次的筛选状态');
                return true;
            }} catch (e) {{ return false; }}
        }}
        
        // 技术分类管理
        const originalTechCategories = new Set([...new Set(allProducts.map(p => p.tech).filter(t => t))]);
        let customTechCategories = new Set();  // 用户添加的自定义分类
        
        // 获取所有技术分类（原始 + 自定义）
        function getAllTechCategories() {{
            return new Set([...originalTechCategories, ...customTechCategories]);
        }}

        // 获取单个产品当前“有效”的技术分类：
        // 如果有自定义标签，则用自定义标签；否则用原始 p.tech
        function getEffectiveTech(p) {{
            const tags = customTags[p.idx];
            if (tags && tags.length > 0) {{
                return tags[0];
            }}
            return p.tech || '';
        }}

        // 根据当前所有产品的有效技术分类，刷新左侧「技术分类」筛选条
        function refreshTechFilter() {{
            const container = document.getElementById('techFilter');
            if (!container) return;

            // 统计每个技术分类当前有多少产品（基于有效分类）
            const counts = {{}};
            allProducts.forEach(p => {{
                const t = getEffectiveTech(p) || '未分类';
                counts[t] = (counts[t] || 0) + 1;
            }});

            const entries = Object.entries(counts).sort((a, b) => b[1] - a[1]);
            const activeTech = document.querySelector('.tech-tag.active')?.dataset.tech || '';

            let html = `<span class="tech-tag ${{activeTech === '' ? 'active' : ''}}" data-tech="">全部</span>`;
            html += entries.map(([t, c]) => {{
                const isActive = activeTech === t;
                return `<span class="tech-tag ${{isActive ? 'active' : ''}}" data-tech="${{t}}">${{t}} (${{c}})</span>`;
            }}).join('');

            container.innerHTML = html;
        }}
        
        // 操作历史（用于撤销）
        let historyStack = [];
        const MAX_HISTORY = 50;
        
        // 分页
        let currentPage = 1;
        let pageSize = 50;
        let filteredProducts = [...allProducts];
        
        // ========================================
        // 操作历史管理
        // ========================================
        function saveToHistory(action, data) {{
            const historyItem = {{
                action: action,
                data: JSON.parse(JSON.stringify(data)),
                timestamp: new Date().toLocaleTimeString()
            }};
            
            historyStack.push(historyItem);
            if (historyStack.length > MAX_HISTORY) {{
                historyStack.shift();
            }}
            
            updateHistoryDisplay();
            document.getElementById('undoBtn').disabled = historyStack.length === 0;
        }}
        
        function undo() {{
            if (historyStack.length === 0) return;
            
            const lastAction = historyStack.pop();
            
            switch (lastAction.action) {{
                case 'delete':
                    lastAction.data.indices.forEach(idx => deletedIndices.delete(idx));
                    showToast('success', `已撤销删除 ${{lastAction.data.indices.length}} 个产品`);
                    break;
                case 'restore':
                    lastAction.data.indices.forEach(idx => deletedIndices.add(idx));
                    showToast('success', `已撤销恢复操作`);
                    break;
                case 'tag':
                    lastAction.data.changes.forEach(change => {{
                        if (change.oldTag) {{
                            customTags[change.idx] = change.oldTag;
                        }} else {{
                            delete customTags[change.idx];
                        }}
                    }});
                    showToast('success', `已撤销标签修改`);
                    break;
            }}
            
            updateHistoryDisplay();
            document.getElementById('undoBtn').disabled = historyStack.length === 0;
            renderProducts();
            updateStats();
            refreshTechFilter();
            scheduleSaveState();
        }}
        
        function updateHistoryDisplay() {{
            const container = document.getElementById('historyList');
            
            if (historyStack.length === 0) {{
                container.innerHTML = `
                    <div class="history-item">
                        <span class="icon">📋</span>
                        <span class="text">等待操作...</span>
                    </div>
                `;
                return;
            }}
            
            const icons = {{ delete: '🗑️', restore: '↩️', tag: '🏷️' }};
            const actions = {{ delete: '删除', restore: '恢复', tag: '标签' }};
            
            container.innerHTML = historyStack.slice(-10).reverse().map(h => `
                <div class="history-item">
                    <span class="icon">${{icons[h.action] || '📋'}}</span>
                    <span class="text">${{actions[h.action] || h.action}} - ${{h.timestamp}}</span>
                </div>
            `).join('');
        }}
        
        // ========================================
        // 筛选和分页
        // ========================================
        function applyFilters() {{
            const searchText = document.getElementById('searchInput').value.toLowerCase();
            const brandFilter = document.getElementById('brandSelect').value;
            const techFilter = document.querySelector('.tech-tag.active')?.dataset.tech || '';
            
            filteredProducts = allProducts.filter(p => {{
                // 搜索
                if (searchText) {{
                    const matchSearch = p.title.toLowerCase().includes(searchText) ||
                                       p.brand.toLowerCase().includes(searchText);
                    if (!matchSearch) return false;
                }}
                
                // 品牌
                if (brandFilter && p.brand !== brandFilter) return false;
                
                // 技术分类（使用“有效”技术分类：自定义标签优先，其次原始 tech）
                const effectiveTech = getEffectiveTech(p);
                if (techFilter && effectiveTech !== techFilter) return false;
                
                return true;
            }});
            
            currentPage = 1;
            renderProducts();
            updatePagination();
        }}
        
        function updatePagination() {{
            const totalPages = Math.ceil(filteredProducts.length / pageSize) || 1;
            document.getElementById('totalPages').textContent = totalPages;
            document.getElementById('pageInput').max = totalPages;
            document.getElementById('pageInput').value = currentPage;
            document.getElementById('prevBtn').disabled = currentPage <= 1;
            document.getElementById('nextBtn').disabled = currentPage >= totalPages;
        }}
        
        function prevPage() {{
            if (currentPage > 1) {{
                currentPage--;
                renderProducts();
                updatePagination();
            }}
        }}
        
        function nextPage() {{
            const totalPages = Math.ceil(filteredProducts.length / pageSize);
            if (currentPage < totalPages) {{
                currentPage++;
                renderProducts();
                updatePagination();
            }}
        }}
        
        // ========================================
        // 选择操作
        // ========================================
        function toggleSelect(idx) {{
            if (selectedIndices.has(idx)) {{
                selectedIndices.delete(idx);
            }} else {{
                selectedIndices.add(idx);
            }}
            renderProducts();
            updateStats();
            scheduleSaveState();
        }}
        
        function selectAllOnPage() {{
            const start = (currentPage - 1) * pageSize;
            const end = start + pageSize;
            const pageProducts = filteredProducts.slice(start, end);
            
            pageProducts.forEach(p => {{
                if (!deletedIndices.has(p.idx)) {{
                    selectedIndices.add(p.idx);
                }}
            }});
            
            renderProducts();
            updateStats();
            scheduleSaveState();
            showToast('success', `已选中 ${{pageProducts.length}} 个产品`);
        }}
        
        function deselectAllOnPage() {{
            const start = (currentPage - 1) * pageSize;
            const end = start + pageSize;
            const pageProducts = filteredProducts.slice(start, end);
            
            pageProducts.forEach(p => selectedIndices.delete(p.idx));
            
            renderProducts();
            updateStats();
            scheduleSaveState();
            showToast('success', '已取消当前页选择');
        }}
        
        // ========================================
        // 删除操作
        // ========================================
        function toggleDelete(idx) {{
            if (deletedIndices.has(idx)) {{
                // 恢复
                saveToHistory('restore', {{ indices: [idx] }});
                deletedIndices.delete(idx);
                showToast('success', '已恢复产品');
            }} else {{
                // 删除
                saveToHistory('delete', {{ indices: [idx] }});
                deletedIndices.add(idx);
                selectedIndices.delete(idx);
                showToast('warning', '已删除产品');
            }}
            renderProducts();
            updateStats();
            scheduleSaveState();
        }}
        
        function deleteSelected() {{
            if (selectedIndices.size === 0) {{
                showToast('warning', '请先选择要删除的产品');
                return;
            }}
            
            const toDelete = [...selectedIndices].filter(idx => !deletedIndices.has(idx));
            if (toDelete.length === 0) {{
                showToast('warning', '选中的产品都已删除');
                return;
            }}
            
            saveToHistory('delete', {{ indices: toDelete }});
            toDelete.forEach(idx => {{
                deletedIndices.add(idx);
                selectedIndices.delete(idx);
            }});
            
            renderProducts();
            updateStats();
            scheduleSaveState();
            showToast('success', `已删除 ${{toDelete.length}} 个产品`);
        }}
        
        function deleteCurrentPage() {{
            const start = (currentPage - 1) * pageSize;
            const end = start + pageSize;
            const pageProducts = filteredProducts.slice(start, end);
            
            const toDelete = pageProducts.map(p => p.idx).filter(idx => !deletedIndices.has(idx));
            if (toDelete.length === 0) {{
                showToast('warning', '当前页产品都已删除');
                return;
            }}
            
            if (!confirm(`确定要删除当前页 ${{toDelete.length}} 个产品吗？`)) return;
            
            saveToHistory('delete', {{ indices: toDelete }});
            toDelete.forEach(idx => {{
                deletedIndices.add(idx);
                selectedIndices.delete(idx);
            }});
            
            renderProducts();
            updateStats();
            scheduleSaveState();
            showToast('success', `已删除当前页 ${{toDelete.length}} 个产品`);
        }}
        
        function deleteBrand() {{
            const brand = document.getElementById('brandSelect').value;
            if (!brand) {{
                showToast('warning', '请先选择一个品牌');
                return;
            }}
            
            const brandProducts = allProducts.filter(p => p.brand === brand);
            const toDelete = brandProducts.map(p => p.idx).filter(idx => !deletedIndices.has(idx));
            
            if (toDelete.length === 0) {{
                showToast('warning', `品牌 "${{brand}}" 的产品都已删除`);
                return;
            }}
            
            if (!confirm(`确定要删除品牌 "${{brand}}" 的 ${{toDelete.length}} 个产品吗？`)) return;
            
            saveToHistory('delete', {{ indices: toDelete, brand: brand }});
            toDelete.forEach(idx => {{
                deletedIndices.add(idx);
                selectedIndices.delete(idx);
            }});
            
            renderProducts();
            updateStats();
            scheduleSaveState();
            showToast('success', `已删除品牌 "${{brand}}" 的 ${{toDelete.length}} 个产品`);
        }}
        
        // ========================================
        // 标签操作
        // ========================================
        function openBatchTagModal() {{
            if (selectedIndices.size === 0) {{
                showToast('warning', '请先选择要修改的产品');
                return;
            }}
            
            document.getElementById('batchTagCount').textContent = selectedIndices.size;
            
            // 生成标签选项
            const allCategories = getAllTechCategories();
            document.getElementById('batchTagOptions').innerHTML = 
                [...allCategories].map(cat => `
                    <span class="tag-option" onclick="selectBatchTag(this, '${{cat}}')">${{cat}}</span>
                `).join('');
            
            document.getElementById('customTagInput').value = '';
            document.getElementById('batchTagModal').classList.add('active');
        }}
        
        function closeBatchTagModal() {{
            document.getElementById('batchTagModal').classList.remove('active');
        }}
        
        function selectBatchTag(el, tag) {{
            document.querySelectorAll('#batchTagOptions .tag-option').forEach(t => t.classList.remove('selected'));
            el.classList.add('selected');
            document.getElementById('customTagInput').value = tag;
        }}
        
        function applyBatchTag() {{
            const newTag = document.getElementById('customTagInput').value.trim();
            if (!newTag) {{
                showToast('warning', '请选择或输入标签');
                return;
            }}
            
            const changes = [];
            selectedIndices.forEach(idx => {{
                const oldTag = customTags[idx] ? [...customTags[idx]] : null;
                changes.push({{ idx, oldTag, newTag }});
                customTags[idx] = [newTag];
            }});
            
            saveToHistory('tag', {{ changes }});

            // 新标签如果不是原始分类，加入自定义分类集合，便于在侧边栏展示
            if (!originalTechCategories.has(newTag)) {{
                customTechCategories.add(newTag);
            }}
            
            closeBatchTagModal();
            refreshTechFilter();
            updateTechCategoriesDisplay();
            renderProducts();
            updateStats();
            scheduleSaveState();
            showToast('success', `已为 ${{selectedIndices.size}} 个产品应用标签 "${{newTag}}"`);
        }}
        
        // ========================================
        // 品牌备注
        // ========================================
        function openBrandNotesModal() {{
            updateExistingBrandNotes();
            document.getElementById('brandNotesModal').classList.add('active');
        }}
        
        function closeBrandNotesModal() {{
            document.getElementById('brandNotesModal').classList.remove('active');
        }}
        
        function setBrandNote(note) {{
            document.getElementById('brandNoteInput').value = note;
        }}
        
        function saveBrandNote() {{
            const brand = document.getElementById('brandNoteSelect').value;
            const note = document.getElementById('brandNoteInput').value.trim();
            
            if (!brand) {{
                showToast('warning', '请选择品牌');
                return;
            }}
            
            if (note) {{
                brandNotes[brand] = note;
                showToast('success', `已保存品牌 "${{brand}}" 的备注`);
            }} else {{
                delete brandNotes[brand];
                showToast('success', `已删除品牌 "${{brand}}" 的备注`);
            }}
            
            updateExistingBrandNotes();
            updateBrandNotesDisplay();
            renderProducts();
            scheduleSaveState();
        }}
        
        function updateExistingBrandNotes() {{
            const container = document.getElementById('existingBrandNotes');
            const notes = Object.entries(brandNotes);
            
            if (notes.length === 0) {{
                container.innerHTML = '<div style="color: var(--text-muted); font-size: 12px;">暂无品牌备注</div>';
                return;
            }}
            
            container.innerHTML = notes.map(([brand, note]) => `
                <div class="brand-note-item">
                    <div>
                        <span class="brand-name">${{brand}}</span>
                        <span class="note-text">${{note}}</span>
                    </div>
                    <button class="card-btn delete" onclick="deleteBrandNote('${{brand}}')">删除</button>
                </div>
            `).join('');
        }}
        
        function deleteBrandNote(brand) {{
            delete brandNotes[brand];
            updateExistingBrandNotes();
            updateBrandNotesDisplay();
            renderProducts();
            scheduleSaveState();
            showToast('success', `已删除品牌 "${{brand}}" 的备注`);
        }}
        
        function updateBrandNotesDisplay() {{
            const container = document.getElementById('brandNotesDisplay');
            const notes = Object.entries(brandNotes);
            
            if (notes.length === 0) {{
                container.innerHTML = '<div style="color: var(--text-muted); font-size: 12px;">暂无品牌备注</div>';
                return;
            }}
            
            container.innerHTML = notes.slice(0, 10).map(([brand, note]) => `
                <div class="brand-note-item">
                    <span class="brand-name">${{brand}}</span>
                    <span class="note-text">${{note}}</span>
                </div>
            `).join('');
        }}
        
        // ========================================
        // 技术分类管理
        // ========================================
        function openTechCategoryModal() {{
            updateAllTechCategoriesList();
            document.getElementById('techCategoryModal').classList.add('active');
        }}
        
        function closeTechCategoryModal() {{
            document.getElementById('techCategoryModal').classList.remove('active');
        }}
        
        function addNewTechCategory() {{
            const input = document.getElementById('newTechCategoryInput');
            const newCategory = input.value.trim();
            
            if (!newCategory) {{
                showToast('warning', '请输入分类名称');
                return;
            }}
            
            if (getAllTechCategories().has(newCategory)) {{
                showToast('warning', '该分类已存在');
                return;
            }}
            
            customTechCategories.add(newCategory);
            input.value = '';
            updateAllTechCategoriesList();
            updateTechCategoriesDisplay();
            showToast('success', `已添加分类 "${{newCategory}}"`);
        }}
        
        function quickAddTech(category) {{
            if (getAllTechCategories().has(category)) {{
                showToast('warning', '该分类已存在');
                return;
            }}
            
            customTechCategories.add(category);
            updateAllTechCategoriesList();
            updateTechCategoriesDisplay();
            showToast('success', `已添加分类 "${{category}}"`);
        }}
        
        function deleteCustomTechCategory(category) {{
            if (originalTechCategories.has(category)) {{
                showToast('warning', '原始分类不可删除');
                return;
            }}
            
            customTechCategories.delete(category);
            updateAllTechCategoriesList();
            updateTechCategoriesDisplay();
            showToast('success', `已删除分类 "${{category}}"`);
        }}
        
        function updateAllTechCategoriesList() {{
            const container = document.getElementById('allTechCategoriesList');
            const allCategories = getAllTechCategories();
            
            container.innerHTML = [...allCategories].map(cat => {{
                const isOriginal = originalTechCategories.has(cat);
                return `
                    <div class="tag-option ${{isOriginal ? '' : 'custom'}}" 
                         style="margin-bottom: 6px; ${{isOriginal ? '' : 'cursor: pointer;'}}"
                         ${{isOriginal ? '' : `onclick="deleteCustomTechCategory('${{cat}}')"` }}>
                        ${{cat}}
                        ${{isOriginal ? '<span style="color: var(--text-muted); font-size: 10px; margin-left: 6px;">(原始)</span>' : '<span style="color: var(--accent); font-size: 10px; margin-left: 6px;">(自定义 - 点击删除)</span>'}}
                    </div>
                `;
            }}).join('');
        }}
        
        function updateTechCategoriesDisplay() {{
            const container = document.getElementById('techCategoriesDisplay');
            
            if (customTechCategories.size === 0) {{
                container.innerHTML = '<div style="color: var(--text-muted); font-size: 12px;">暂无自定义分类</div>';
                return;
            }}
            
            container.innerHTML = [...customTechCategories].map(cat => `
                <div style="padding: 4px 8px; background: rgba(255,107,157,0.1); border-radius: 4px; margin-bottom: 4px; font-size: 12px;">
                    ${{cat}}
                </div>
            `).join('');
        }}
        
        // ========================================
        // 渲染产品
        // ========================================
        function renderProducts() {{
            const container = document.getElementById('productsGrid');
            const start = (currentPage - 1) * pageSize;
            const end = start + pageSize;
            const pageProducts = filteredProducts.slice(start, end);
            
            container.innerHTML = pageProducts.map(p => {{
                const isSelected = selectedIndices.has(p.idx);
                const isDeleted = deletedIndices.has(p.idx);
                const productTags = customTags[p.idx] || [];
                const brandNote = brandNotes[p.brand];
                const csvRow = (typeof csvData[p.idx] === 'object' && csvData[p.idx] !== null) ? csvData[p.idx] : {{}};
                const imgUrl = (p.img_url && (p.img_url.startsWith('http') || p.img_url.startsWith('//'))) ? p.img_url : (csvRow['产品图片'] || csvRow['图片URL'] || csvRow['image_url'] || csvRow['img_url'] || '');
                
                return `
                    <div class="product-card ${{isSelected ? 'selected' : ''}} ${{isDeleted ? 'deleted' : ''}}">
                        <label class="card-checkbox">
                            <input type="checkbox" ${{isSelected ? 'checked' : ''}} onchange="toggleSelect(${{p.idx}})">
                        </label>
                        <img class="card-image" src="${{imgUrl}}" alt="${{escapeHtml(p.title)}}" onerror="this.src='data:image/svg+xml,<svg xmlns=%22http://www.w3.org/2000/svg%22 viewBox=%220 0 100 100%22><rect fill=%22%23f0f0f0%22 width=%22100%22 height=%22100%22/><text x=%2250%22 y=%2250%22 text-anchor=%22middle%22 dy=%22.3em%22 fill=%22%23999%22>无图片</text></svg>'">
                        <div class="card-body">
                            <div class="card-brand">
                                ${{p.brand}}
                                ${{brandNote ? `<span style="color: var(--warning); font-weight: normal;">(${{brandNote}})</span>` : ''}}
                            </div>
                            <div class="card-title">${{escapeHtml(p.title)}}</div>
                            <div class="card-tags">
                                <span class="card-tag tech editable" onclick="editSingleTag(${{p.idx}})">${{productTags.length > 0 ? productTags[0] : (p.tech || '未分类')}}</span>
                                ${{p.style ? `<span class="card-tag style">${{p.style}}</span>` : ''}}
                            </div>
                            <div class="card-meta">
                                <span class="card-price">${{p.currency}} ${{p.price}}</span>
                                <div class="card-actions">
                                    <button class="card-btn" onclick="window.open('${{p.product_url}}', '_blank')">🔗</button>
                                    <button class="card-btn delete" onclick="toggleDelete(${{p.idx}})">
                                        ${{isDeleted ? '↩️ 恢复' : '🗑️'}}
                                    </button>
                                </div>
                            </div>
                        </div>
                    </div>
                `;
            }}).join('');
        }}
        
        function editSingleTag(idx) {{
            const currentTag = customTags[idx]?.[0] || allProducts.find(p => p.idx === idx)?.tech || '';
            const newTag = prompt('输入新标签:', currentTag);
            
            if (newTag !== null && newTag.trim()) {{
                const oldTag = customTags[idx] ? [...customTags[idx]] : null;
                saveToHistory('tag', {{ changes: [{{ idx: idx, oldTag: oldTag, newTag: newTag.trim() }}] }});
                customTags[idx] = [newTag.trim()];
                
                // 新标签如果不是原始分类，加入自定义分类集合
                if (!originalTechCategories.has(newTag.trim())) {{
                    customTechCategories.add(newTag.trim());
                }}

                refreshTechFilter();
                updateTechCategoriesDisplay();
                renderProducts();
                updateStats();
                scheduleSaveState();
                showToast('success', '标签已更新');
            }}
        }}
        
        // ========================================
        // 导出 CSV
        // ========================================
        function exportCSV() {{
            // 过滤掉已删除的
            const keepIndices = new Set(allProducts.map(p => p.idx).filter(idx => !deletedIndices.has(idx)));
            
            // 构建导出数据
            const exportData = [];
            
            allProducts.forEach(p => {{
                if (!keepIndices.has(p.idx)) return;
                
                const row = csvData[p.idx];
                const newRow = {{ ...row }};
                
                // 添加自定义标签
                if (customTags[p.idx] && customTags[p.idx].length > 0) {{
                    newRow['修改后的标签'] = customTags[p.idx].join('; ');
                    newRow['技术分类'] = customTags[p.idx][0];  // 覆盖原标签
                }} else {{
                    newRow['修改后的标签'] = '';
                }}
                
                // 添加品牌备注
                newRow['品牌备注'] = brandNotes[p.brand] || '';
                
                // 添加预期图片路径
                newRow['预期图片路径'] = p.expected_image_path;
                
                exportData.push(newRow);
            }});
            
            if (exportData.length === 0) {{
                showToast('danger', '没有可导出的产品');
                return;
            }}
            
            // 按品牌排序，形成稳定文档（不混在一起）
            exportData.sort((a, b) => (a['品牌'] || '').localeCompare(b['品牌'] || ''));
            
            downloadCSV(exportData, 'products_final_filtered.csv');
            showToast('success', `已导出 ${{exportData.length}} 个产品（按品牌排序）`);
        }}
        
        // 导出当前选中品牌的产品（一个品牌一份完整 CSV）
        function exportCurrentBrandCSV() {{
            const brand = (document.getElementById('brandSelect') && document.getElementById('brandSelect').value) || '';
            if (!brand) {{
                showToast('warning', '请先在左侧「品牌筛选」选择要导出的品牌');
                return;
            }}
            const keepIndices = new Set(allProducts.map(p => p.idx).filter(idx => !deletedIndices.has(idx)));
            const exportData = [];
            allProducts.forEach(p => {{
                if (!keepIndices.has(p.idx) || p.brand !== brand) return;
                const row = csvData[p.idx];
                const newRow = {{ ...row }};
                if (customTags[p.idx] && customTags[p.idx].length > 0) {{
                    newRow['修改后的标签'] = customTags[p.idx].join('; ');
                    newRow['技术分类'] = customTags[p.idx][0];
                }} else {{
                    newRow['修改后的标签'] = '';
                }}
                newRow['品牌备注'] = brandNotes[p.brand] || '';
                newRow['预期图片路径'] = p.expected_image_path;
                exportData.push(newRow);
            }});
            if (exportData.length === 0) {{
                showToast('warning', `品牌 "${{brand}}" 没有可导出的产品（可能已全部删除）`);
                return;
            }}
            const safeName = brand.replace(/[\\\\/:*?"<>|\\s]+/g, '_').slice(0, 80);
            downloadCSV(exportData, `products_export_${{safeName}}.csv`);
            showToast('success', `已导出品牌 "${{brand}}" 的 ${{exportData.length}} 个产品`);
        }}
        
        // 导出当前勾选中的产品（单文件，按品牌排序）
        function exportSelectedCSV() {{
            const indices = [...selectedIndices].filter(idx => !deletedIndices.has(idx));
            if (indices.length === 0) {{
                showToast('warning', '请先勾选要导出的产品（可全选当前页或按品牌/关键词筛选后全选）');
                return;
            }}
            const exportData = [];
            indices.forEach(idx => {{
                const p = allProducts.find(x => x.idx === idx);
                if (!p) return;
                const row = csvData[p.idx];
                const newRow = {{ ...row }};
                if (customTags[p.idx] && customTags[p.idx].length > 0) {{
                    newRow['修改后的标签'] = customTags[p.idx].join('; ');
                    newRow['技术分类'] = customTags[p.idx][0];
                }} else {{ newRow['修改后的标签'] = ''; }}
                newRow['品牌备注'] = brandNotes[p.brand] || '';
                newRow['预期图片路径'] = p.expected_image_path;
                exportData.push(newRow);
            }});
            exportData.sort((a, b) => (a['品牌'] || '').localeCompare(b['品牌'] || ''));
            downloadCSV(exportData, 'products_export_selected.csv');
            showToast('success', `已导出选中 ${{exportData.length}} 个产品`);
        }}
        
        // 选中项按品牌分文件导出（每个有选中产品的品牌一个 CSV）
        function exportSelectedByBrandCSV() {{
            const indices = [...selectedIndices].filter(idx => !deletedIndices.has(idx));
            if (indices.length === 0) {{
                showToast('warning', '请先勾选要导出的产品');
                return;
            }}
            const byBrand = {{}};
            indices.forEach(idx => {{
                const p = allProducts.find(x => x.idx === idx);
                if (!p) return;
                if (!byBrand[p.brand]) byBrand[p.brand] = [];
                const row = csvData[p.idx];
                const newRow = {{ ...row }};
                if (customTags[p.idx] && customTags[p.idx].length > 0) {{
                    newRow['修改后的标签'] = customTags[p.idx].join('; ');
                    newRow['技术分类'] = customTags[p.idx][0];
                }} else {{ newRow['修改后的标签'] = ''; }}
                newRow['品牌备注'] = brandNotes[p.brand] || '';
                newRow['预期图片路径'] = p.expected_image_path;
                byBrand[p.brand].push(newRow);
            }});
            const brands = Object.keys(byBrand);
            brands.forEach((brand, i) => {{
                const exportData = byBrand[brand];
                const safeName = brand.replace(/[\\\\/:*?"<>|\\s]+/g, '_').slice(0, 80);
                setTimeout(() => downloadCSV(exportData, `products_export_${{safeName}}.csv`), i * 300);
            }});
            showToast('success', `已按品牌导出 ${{brands.length}} 个文件，共 ${{indices.length}} 个产品`);
        }}
        
        function downloadCSV(exportData, filename) {{
            const headers = Object.keys(exportData[0]);
            let csv = headers.map(h => `"${{h}}"`).join(',') + '\\n';
            exportData.forEach(row => {{
                csv += headers.map(h => {{
                    const val = row[h] ?? '';
                    const str = String(val).replace(/"/g, '\\\\"');
                    return `"${{str}}"`;
                }}).join(',') + '\\n';
            }});
            const blob = new Blob([csv], {{ type: 'text/csv;charset=utf-8;' }});
            const url = URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = filename;
            a.click();
            URL.revokeObjectURL(url);
        }}
        
        // ========================================
        // 工具函数
        // ========================================
        function escapeHtml(text) {{
            const div = document.createElement('div');
            div.textContent = text || '';
            return div.innerHTML;
        }}
        
        function updateStats() {{
            document.getElementById('statSelected').textContent = selectedIndices.size;
            document.getElementById('statDeleted').textContent = deletedIndices.size;
            document.getElementById('statKeep').textContent = allProducts.length - deletedIndices.size;
            document.getElementById('statTagged').textContent = Object.keys(customTags).length;
        }}
        
        function showToast(type, message) {{
            const container = document.getElementById('toastContainer');
            const toast = document.createElement('div');
            toast.className = `toast ${{type}}`;
            
            const icons = {{ success: '✅', warning: '⚠️', danger: '❌' }};
            toast.innerHTML = `
                <span class="icon">${{icons[type] || '📢'}}</span>
                <span class="message">${{message}}</span>
            `;
            
            container.appendChild(toast);
            
            setTimeout(() => {{
                toast.style.animation = 'slideIn 0.3s ease reverse';
                setTimeout(() => toast.remove(), 300);
            }}, 3000);
        }}
        
        // ========================================
        // 事件监听
        // ========================================
        document.getElementById('searchInput').addEventListener('input', applyFilters);
        document.getElementById('brandSelect').addEventListener('change', applyFilters);
        document.getElementById('pageSizeSelect').addEventListener('change', (e) => {{
            pageSize = parseInt(e.target.value);
            currentPage = 1;
            renderProducts();
            updatePagination();
        }});
        document.getElementById('pageInput').addEventListener('change', (e) => {{
            const page = parseInt(e.target.value);
            const totalPages = Math.ceil(filteredProducts.length / pageSize);
            if (page >= 1 && page <= totalPages) {{
                currentPage = page;
                renderProducts();
                updatePagination();
            }}
        }});
        
        // 技术分类点击
        document.getElementById('techFilter').addEventListener('click', (e) => {{
            if (e.target.classList.contains('tech-tag')) {{
                document.querySelectorAll('.tech-tag').forEach(t => t.classList.remove('active'));
                e.target.classList.add('active');
                applyFilters();
            }}
        }});
        
        // 品牌列表点击
        document.getElementById('brandList').addEventListener('click', (e) => {{
            const item = e.target.closest('.brand-item');
            if (item) {{
                const brand = item.dataset.brand;
                document.getElementById('brandSelect').value = brand;
                applyFilters();
            }}
        }});
        
        // ========================================
        // 快捷键
        // ========================================
        document.addEventListener('keydown', (e) => {{
            // Ctrl+Z: 撤销
            if (e.ctrlKey && e.key === 'z') {{
                e.preventDefault();
                undo();
            }}
            
            // Ctrl+A: 全选当前页
            if (e.ctrlKey && e.key === 'a') {{
                e.preventDefault();
                selectAllOnPage();
            }}
            
            // Delete: 删除选中
            if (e.key === 'Delete') {{
                e.preventDefault();
                deleteSelected();
            }}
            
            // Ctrl+S: 导出
            if (e.ctrlKey && e.key === 's') {{
                e.preventDefault();
                exportCSV();
            }}
        }});
        
        // ========================================
        // 初始化
        // ========================================
        if (!loadState()) {{
            renderProducts();
            updatePagination();
            updateStats();
            updateTechCategoriesDisplay();
            refreshTechFilter();
        }}
        
        console.log('🎀 UniBeauty 高级筛选面板 v3.0 已加载');
        console.log('产品总数:', allProducts.length);
        console.log('原始技术分类:', originalTechCategories.size);
    </script>
</body>
</html>'''
    
    # 写入文件
    output_path.write_text(html_content, encoding='utf-8')
    
    file_size_kb = output_path.stat().st_size / 1024
    
    print(f"{'='*80}")
    print(f"✅ 高级筛选面板已生成")
    print(f"{'='*80}\n")
    
    print(f"📊 统计信息:")
    if prefilter_stats:
        print(f"   原始产品数: {prefilter_stats['total']}")
        print(f"   预筛选后: {prefilter_stats['kept']}")
    print(f"   当前产品数: {total}")
    print(f"   品牌数: {len(brands)}")
    print(f"   技术分类: {len(tech_categories)}")
    print(f"   文件大小: {file_size_kb:.2f} KB\n")
    
    print(f"📁 输出文件:")
    print(f"   {output_path}\n")
    
    print(f"【v3.0 新增功能】")
    print(f"   ✓ 自动预筛选非睫毛产品")
    print(f"   ✓ 自动过滤组合套装（10对以上）")
    print(f"   ✓ 导出被过滤产品列表\n")
    
    print(f"【核心功能】")
    print(f"   ✓ 全选当前页 / 取消当前页")
    print(f"   ✓ 删除选中 / 删除当前页 / 删除整个品牌")
    print(f"   ✓ Ctrl+Z 撤销所有操作")
    print(f"   ✓ 批量修改标签（选中 → 点击按钮）")
    print(f"   ✓ 单个标签编辑（点击标签）")
    print(f"   ✓ 品牌备注管理")
    print(f"   ✓ 导出 CSV（包含修改后的标签 + 品牌备注 + 图片路径）\n")
    
    print(f"【快捷键】")
    print(f"   Ctrl+Z     撤销")
    print(f"   Ctrl+A     全选当前页")
    print(f"   Delete     删除选中")
    print(f"   Ctrl+S     导出 CSV\n")
    
    return output_path


def main():
    parser = argparse.ArgumentParser(
        description="生成高级筛选面板 v3.0（含图片URL预筛选）",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例：
  # 基本用法（自动预筛选）
  python3 advanced_filter_dashboard_v3.py products_classified.csv

  # 跳过预筛选（保留所有产品）
  python3 advanced_filter_dashboard_v3.py products_classified.csv --no-prefilter

  # 严格套装过滤（所有套装都过滤）
  python3 advanced_filter_dashboard_v3.py products_classified.csv --strict-combo

输出：
  - products_advanced_filter.html（高级筛选面板）
  - products_prefiltered_excluded.csv（被预筛选过滤的产品）
  - 用户操作后导出：products_final_filtered.csv

v3.0 新增功能：
  ✓ 自动预筛选非睫毛产品（卫衣、指甲、头发等）
  ✓ 自动过滤组合套装（10对以上）
  ✓ 导出被过滤产品列表

核心功能：
  ✓ 全选当前页 / 批量删除
  ✓ Ctrl+Z 撤销所有操作
  ✓ 批量修改标签 / 自定义标签
  ✓ 品牌备注（适合电商/线下等）
  ✓ 删除整个品牌（可撤回）
  ✓ 导出含修改标签 + 图片路径的 CSV
        """
    )
    
    parser.add_argument("csv_file", help="CSV 文件路径")
    parser.add_argument("--output", default="products_advanced_filter.html",
                       help="输出 HTML 文件名")
    parser.add_argument("--no-prefilter", action="store_true",
                       help="跳过预筛选（保留所有产品）")
    parser.add_argument("--strict-combo", action="store_true",
                       help="严格过滤所有套装（默认只过滤10对以上）")
    
    args = parser.parse_args()
    
    csv_path = Path(args.csv_file)
    if not csv_path.exists():
        print(f"❌ 找不到文件: {csv_path}")
        return
    
    generate_dashboard(
        csv_path, 
        Path(args.output),
        no_prefilter=args.no_prefilter,
        strict_combo=args.strict_combo
    )


if __name__ == "__main__":
    main()
