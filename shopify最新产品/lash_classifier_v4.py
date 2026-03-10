#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
UniBeauty 产品分类器 v4.0

功能：根据产品标题、类型、标签自动分类假睫毛产品
输入：产品基本信息
输出：技术分类、风格分类、置信度

================================================================================
分类维度1：技术分类（8个）
================================================================================

| 分类         | 说明                                    | 典型关键词 |
|--------------|----------------------------------------|-----------|
| 嫁接睫毛     | DIY自己嫁接的单根/束状接胶式              | cluster, DIY lash, segment cluster |
| 条装式       | 完整条装产品（需要胶水）                  | strip, false lash, band |
| 分段DIY      | 分段模块化产品（需要胶水）                | segment, piece, half lash |
| 免胶分段     | 无需胶水的分段款                         | press-on segment, no glue segment |
| 免胶条装式   | 睫毛自带胶水，不需要额外涂抹              | self-adhesive, pre-glued, sticky band |
| 硬磁吸佩戴   | 小磁铁块/磁力眼线笔粘贴                  | magnetic, magnet eyeliner |
| 软磁吸佩戴   | 上下两块大磁铁（新技术）                  | sandwich magnet, dual magnet |
| 其他睫毛     | 美容院单根嫁接展示、工具配件等            | salon extension, professional |

================================================================================
分类维度2：风格分类（4个）
================================================================================

| 分类     | 说明           | 典型关键词 |
|----------|---------------|-----------|
| 自然款   | 日常自然风格    | natural, everyday, subtle |
| 夸张款   | 夜店聚会风格    | dramatic, bold, glam |
| 蓬松款   | 空气蓬松风格    | fluffy, wispy, volume |
| 其他风格 | 其他风格       | - |

================================================================================
"""

import re
import pandas as pd
from typing import Dict, Tuple, Optional, List


class LashClassifierV4:
    """产品分类器 v4.0"""
    
    # ========================================
    # 技术分类关键词（按优先级排序，先匹配的优先）
    # ========================================
    TECH_KEYWORDS = {
        # 1. 软磁吸佩戴 - 最新技术，上下两块大磁铁
        '软磁吸佩戴': [
            'sandwich', 'sandwich magnet', 'dual magnet', 'double magnet', 'twin magnet',
            'magnet clip', 'clip-on magnet', 'clip on magnet', 'reusable magnet',
            '双磁', '夹磁', '软磁', '大磁铁', '夹片',
            # 特征：通常强调 "no eyeliner" 或 "no magnetic liner"
            'no liner magnet', 'liner-free magnet', 'no eyeliner',
            # One Two Lash 等品牌特征
            'one two lash', 'onetwo',
        ],
        
        # 2. 硬磁吸佩戴 - 小磁铁块/磁力眼线笔
        '硬磁吸佩戴': [
            'magnetic', 'magnet lash', 'magnetic lash', 'magnet eyeliner',
            'magnetic liner', 'magnetic eyeliner', '5 magnet', '10 magnet',
            '磁', '磁吸', '磁铁', '磁石', '磁性眼线',
            'magnetic strip', 'magnet strip',
        ],
        
        # 3. 免胶条装式 - 自带胶水
        '免胶条装式': [
            'self-adhesive', 'self adhesive', 'pre-glued', 'preglued',
            'pre glued', 'sticky band', 'sticky strip', 'no glue strip',
            'glue-free strip', 'adhesive strip', 'stick-on',
            '自粘', '免胶条', '自带胶', '预涂胶', '免涂胶',
            'peel and stick', 'peel & stick',
        ],
        
        # 4. 免胶分段 - 无需胶水的分段款
        '免胶分段': [
            'press-on cluster', 'press on cluster', 'press-on lash cluster',
            'no glue cluster', 'glue-free cluster', 'glueless cluster',
            'self-adhesive cluster', 'self-adhesive segment',
            'glue-free segment', 'no glue segment',
            'press-on segment', 'bond & seal', 'bond and seal',
            '免胶分段', '免胶束', '自粘束', '免胶簇',
            # Lashify 等品牌的特征词
            'gossamer', 'underlash', 'under lash', 'lashify',
            # 常见免胶分段产品特征
            'wispy cluster no glue', 'cluster no glue',
        ],
        
        # 5. 分段DIY - 需要胶水的分段款
        '分段DIY': [
            'segment', 'cluster', 'clusters', 'lash cluster', 'lash clusters',
            'individual cluster', 'diy cluster', 'cluster lash',
            'piece', 'modular', 'partial', 'half lash',
            'wispy cluster', 'c-curl cluster', 'd-curl cluster',
            '分段', '片段', '模块', '半条', '可拆', '拼接', '簇',
            'diy lash', 'at home lash',
        ],
        
        # 6. 嫁接睫毛 - DIY自己嫁接（非美容院）
        '嫁接睫毛': [
            'extension cluster', 'diy extension', 'home extension',
            'at-home extension', 'lash extension kit',
            '嫁接', '束状嫁接', '单束嫁接', 'self extension',
            'individual extension', 'volume fan', 'premade fan',
            'promade fan', 'easy fan', 'mega volume',
            # DIY 嫁接特征
            'lash tray', 'loose lash', 'lash tile',
        ],
        
        # 7. 条装式 - 传统条装（需要胶水）
        '条装式': [
            'strip lash', 'strip', 'false lash', 'falsies', 'band lash',
            'full strip', 'lash strip', 'faux lash', 'fake lash',
            '条装', '一体', '整条', '全条', '假睫毛',
            '3d lash', '5d lash', 'mink lash', 'silk lash', 'faux mink',
            'dramatic lash', 'natural lash', 'wispy lash',
        ],
        
        # 8. 其他睫毛 - 美容院专用、工具等
        '其他睫毛': [
            # 美容院专用单根
            'salon extension', 'professional extension', 'classic extension',
            'single extension', 'individual extension',  # 专业单根
            '美容院', '专业嫁接', '单根',
            # 配件工具
            'lash glue', 'lash adhesive', 'lash sealer', 'lash remover',
            'lash applicator', 'lash tweezer', 'lash brush',
            '睫毛胶', '卸妆', '镊子', '刷子',
            # 通用睫毛词（最低优先级）
            'lash', 'eyelash', '睫毛', '假睫', 'eye lash',
        ]
    }
    
    # 分类优先级（数字越小优先级越高）
    TECH_PRIORITY = {
        '软磁吸佩戴': 1,
        '硬磁吸佩戴': 2,
        '免胶条装式': 3,
        '免胶分段': 4,
        '分段DIY': 5,
        '嫁接睫毛': 6,
        '条装式': 7,
        '其他睫毛': 99,
    }
    
    # ========================================
    # 风格分类关键词
    # ========================================
    STYLE_KEYWORDS = {
        '自然款': [
            'natural', 'nude', 'everyday', 'light', 'subtle', 'soft',
            'office', 'daily', 'simple', 'minimal', 'invisible band',
            '自然', '日常', '淡', '轻', '自然款', 'natural look',
            'everyday wear', '上班', '通勤', '裸感',
            'a01', 'a02', 'a03',  # 常见自然款型号
        ],
        '夸张款': [
            'dramatic', 'bold', 'exaggerated', 'statement', 'glam', 'fierce',
            'party', 'club', 'stage', 'performance', 'extra',
            '夸张', '大气', '戏剧', '夜店', 'dramatic look', '聚会',
            '派对', '舞台', '浓密', 'thick', 'heavy',
            '25mm', '30mm',  # 超长款
        ],
        '蓬松款': [
            'fluffy', 'volume', 'full', 'wispy', 'volumized', 'feathery',
            'airy', 'lightweight', 'flutter', 'feather', 'soft volume',
            '蓬松', '蓬蓬', '空气', '毛茸茸', '羽毛感', 'fluffy lash',
            '轻盈', '飘逸',
        ],
        '其他风格': [
            'style', '风格', 'look', '款式', 'type', '类型'
        ]
    }
    
    # ========================================
    # 排除关键词（非睫毛产品）
    # ========================================
    EXCLUDE_KEYWORDS = [
        # 头发类
        'hair extension', 'hair weave', 'wig', 'hairpiece', 'hair piece',
        'ponytail', 'braid', 'hair clip', 'hair band', 'headband',
        '假发', '发片', '接发', '发套', '发箍', '发带',
        
        # 身体毛发
        'beard', 'mustache', 'chest hair', 'body hair',
        '胡须', '胡子', '体毛',
        
        # 眉毛（非睫毛）
        'eyebrow', 'brow',
        '眉', '眉毛',
        
        # 指甲类
        'nail', 'nails', 'press-on nail', 'press-on nails', 'manicure', 'pedicure',
        '指甲', '美甲', '甲片',
        
        # 其他
        'hoodie', 'sweater', 'shirt', 'clothing',
        '卫衣', '衣服',
    ]
    
    def __init__(self):
        """初始化分类器"""
        self.tech_categories = list(self.TECH_KEYWORDS.keys())
        self.style_categories = list(self.STYLE_KEYWORDS.keys())
    
    def _preprocess_text(self, text: str) -> str:
        """预处理文本"""
        if not text or not isinstance(text, str):
            return ""
        text = text.lower().strip()
        text = re.sub(r'[^\w\s\-]', ' ', text)
        return text
    
    def _check_excluded(self, text: str) -> Tuple[bool, str]:
        """
        检查是否是排除的产品类型
        
        Returns:
            (是否排除, 匹配到的排除词)
        """
        if not text:
            return False, ""
        
        text = self._preprocess_text(text)
        
        for exclude_word in self.EXCLUDE_KEYWORDS:
            exclude_word_lower = exclude_word.lower()
            if re.search(r'\b' + re.escape(exclude_word_lower) + r'\b', text):
                return True, exclude_word
        
        return False, ""
    
    def _calculate_score(self, text: str, keywords: List[str]) -> Tuple[float, int, List[str]]:
        """
        计算匹配分数
        
        Returns:
            (置信度 0-1, 匹配关键词数, 匹配到的关键词列表)
        """
        if not text or not keywords:
            return 0.0, 0, []
        
        text = self._preprocess_text(text)
        matched_keywords = []
        
        for keyword in keywords:
            keyword_lower = keyword.lower()
            # 完整单词匹配
            if re.search(r'\b' + re.escape(keyword_lower) + r'\b', text):
                matched_keywords.append(keyword)
        
        match_count = len(matched_keywords)
        confidence = min(match_count / max(len(keywords), 1), 1.0)
        
        return confidence, match_count, matched_keywords
    
    def classify_tech(self, text: str) -> Tuple[str, float, List[str]]:
        """
        分类技术分类
        
        Returns:
            (分类名称, 置信度, 匹配到的关键词)
        """
        if not text:
            return '其他睫毛', 0.1, []
        
        text_lower = self._preprocess_text(text)
        
        # 特殊规则：如果包含 "no glue" 或 "glue-free" + "cluster/segment"，优先免胶分段
        if ('no glue' in text_lower or 'glue-free' in text_lower or 'glueless' in text_lower or 'press-on' in text_lower or 'press on' in text_lower):
            if ('cluster' in text_lower or 'segment' in text_lower):
                return '免胶分段', 0.8, ['no glue cluster']
        
        # 特殊规则：如果包含 "sandwich" 或 "dual magnet"，优先软磁吸
        if 'sandwich' in text_lower or 'dual magnet' in text_lower or 'double magnet' in text_lower:
            return '软磁吸佩戴', 0.8, ['sandwich/dual magnet']
        
        # 收集所有匹配的分类
        matches = []
        
        for category, keywords in self.TECH_KEYWORDS.items():
            confidence, count, matched = self._calculate_score(text, keywords)
            if count > 0:
                priority = self.TECH_PRIORITY.get(category, 99)
                matches.append({
                    'category': category,
                    'confidence': confidence,
                    'count': count,
                    'matched': matched,
                    'priority': priority,
                })
        
        if not matches:
            return '其他睫毛', 0.1, []
        
        # 按优先级排序，优先级相同则按匹配数排序
        matches.sort(key=lambda x: (x['priority'], -x['count']))
        
        best = matches[0]
        
        # 如果最高匹配是 "其他睫毛" 且只匹配了通用词，降低置信度
        if best['category'] == '其他睫毛':
            best['confidence'] = min(best['confidence'], 0.3)
        
        return best['category'], round(best['confidence'], 2), best['matched']
    
    def classify_style(self, text: str) -> Tuple[str, float, List[str]]:
        """
        分类风格分类
        
        Returns:
            (分类名称, 置信度, 匹配到的关键词)
        """
        if not text:
            return '其他风格', 0.1, []
        
        best_category = '其他风格'
        best_confidence = 0.0
        best_matched = []
        
        for category, keywords in self.STYLE_KEYWORDS.items():
            confidence, count, matched = self._calculate_score(text, keywords)
            
            if confidence > best_confidence:
                best_confidence = confidence
                best_category = category
                best_matched = matched
        
        # 如果最高分很低，默认为"其他风格"
        if best_confidence < 0.1:
            best_category = '其他风格'
            best_confidence = 0.1
        
        return best_category, round(best_confidence, 2), best_matched
    
    def classify_full(self, product_info: Dict) -> Dict:
        """
        完整分类
        
        Args:
            product_info: {
                '产品标题': str,
                '产品类型': str,
                '标签': str,
                '产品链接': str  # 可选
            }
        
        Returns:
            {
                '技术分类': str,
                '技术置信度': float,
                '技术匹配词': str,
                '风格分类': str,
                '风格置信度': float,
                '风格匹配词': str,
                '状态': str  # 'valid' or 'excluded'
                '排除原因': str  # 如果被排除
            }
        """
        # 提取信息
        title = str(product_info.get('产品标题', '') or '')
        product_type = str(product_info.get('产品类型', '') or '')
        tags = str(product_info.get('标签', '') or '')
        url = str(product_info.get('产品链接', '') or '')
        
        # 合并所有文本
        combined_text = f"{title} {product_type} {tags} {url}"
        
        # 检查是否是排除的产品
        is_excluded, exclude_word = self._check_excluded(combined_text)
        if is_excluded:
            return {
                '技术分类': 'N/A',
                '技术置信度': 0.0,
                '技术匹配词': '',
                '风格分类': 'N/A',
                '风格置信度': 0.0,
                '风格匹配词': '',
                '状态': '已排除',
                '排除原因': exclude_word,
            }
        
        # 分类
        tech_class, tech_conf, tech_matched = self.classify_tech(combined_text)
        style_class, style_conf, style_matched = self.classify_style(combined_text)
        
        return {
            '技术分类': tech_class,
            '技术置信度': tech_conf,
            '技术匹配词': ', '.join(tech_matched[:3]),  # 最多显示3个
            '风格分类': style_class,
            '风格置信度': style_conf,
            '风格匹配词': ', '.join(style_matched[:3]),
            '状态': 'valid',
            '排除原因': '',
        }


def process_csv(input_csv: str, output_csv: str = None):
    """
    处理 CSV 文件，添加分类
    
    Args:
        input_csv: 输入 CSV 路径
        output_csv: 输出 CSV 路径（默认在原文件名后加 _classified）
    """
    from pathlib import Path
    
    input_path = Path(input_csv)
    if not input_path.exists():
        raise FileNotFoundError(f"找不到文件: {input_csv}")
    
    if output_csv is None:
        output_csv = input_path.stem + '_classified_v4.csv'
    
    print(f"\n{'='*80}")
    print(f"🎀 UniBeauty 产品分类器 v4.0")
    print(f"{'='*80}\n")
    
    # 读取 CSV
    print(f"📖 读取: {input_csv}")
    df = pd.read_csv(input_csv, encoding='utf-8').fillna('')
    total = len(df)
    print(f"   共 {total} 个产品\n")
    
    # 初始化分类器
    classifier = LashClassifierV4()
    
    # 分类
    print(f"🔍 开始分类...")
    
    results = []
    for idx, row in df.iterrows():
        if idx > 0 and idx % 1000 == 0:
            print(f"   进度: {idx}/{total}")
        
        product_info = {
            '产品标题': row.get('产品标题', ''),
            '产品类型': row.get('产品类型', ''),
            '标签': row.get('标签', ''),
            '产品链接': row.get('产品链接', ''),
        }
        
        result = classifier.classify_full(product_info)
        results.append(result)
    
    print(f"   ✓ 分类完成\n")
    
    # 添加分类结果到 DataFrame
    for key in ['技术分类', '技术置信度', '技术匹配词', '风格分类', '风格置信度', '风格匹配词', '状态', '排除原因']:
        df[key] = [r[key] for r in results]
    
    # 保存
    df.to_csv(output_csv, index=False, encoding='utf-8')
    print(f"💾 保存: {output_csv}\n")
    
    # 统计
    print(f"{'='*80}")
    print(f"📊 分类统计")
    print(f"{'='*80}\n")
    
    # 技术分类统计
    print(f"【技术分类】")
    tech_counts = df['技术分类'].value_counts()
    for cat, count in tech_counts.items():
        pct = count / total * 100
        print(f"   {cat:12} : {count:6d}  ({pct:5.1f}%)")
    
    print(f"\n【风格分类】")
    style_counts = df['风格分类'].value_counts()
    for cat, count in style_counts.items():
        pct = count / total * 100
        print(f"   {cat:12} : {count:6d}  ({pct:5.1f}%)")
    
    # 排除统计
    excluded = df[df['状态'] == '已排除']
    if len(excluded) > 0:
        print(f"\n【已排除】: {len(excluded)} 个产品")
        exclude_reasons = excluded['排除原因'].value_counts()
        for reason, count in exclude_reasons.head(5).items():
            print(f"   {reason}: {count}")
    
    print(f"\n{'='*80}")
    print(f"✅ 分类完成")
    print(f"{'='*80}\n")


def test_classifier():
    """测试分类器"""
    classifier = LashClassifierV4()
    
    test_cases = [
        # 嫁接睫毛
        {'产品标题': 'DIY Lash Extension Cluster Kit 0.07mm', '产品类型': '', '标签': ''},
        {'产品标题': 'Premade Volume Fan 5D 0.07', '产品类型': '', '标签': ''},
        
        # 条装式
        {'产品标题': 'Mink Strip Lash Natural', '产品类型': '', '标签': ''},
        {'产品标题': '3D Faux Mink False Eyelashes', '产品类型': '', '标签': ''},
        
        # 分段DIY
        {'产品标题': 'Lash Clusters Individual Wispy', '产品类型': '', '标签': ''},
        {'产品标题': 'DIY Segment Lash Kit', '产品类型': '', '标签': ''},
        
        # 免胶分段
        {'产品标题': 'Press-On Lash Clusters No Glue', '产品类型': '', '标签': ''},
        {'产品标题': 'Gossamer Lash Underlash', '产品类型': '', '标签': ''},
        
        # 免胶条装式
        {'产品标题': 'Self-Adhesive Strip Lash', '产品类型': '', '标签': ''},
        {'产品标题': 'Pre-Glued False Eyelashes', '产品类型': '', '标签': ''},
        
        # 硬磁吸
        {'产品标题': 'Magnetic Eyelashes with Liner', '产品类型': '', '标签': ''},
        {'产品标题': '5 Magnet Lash Kit', '产品类型': '', '标签': ''},
        
        # 软磁吸
        {'产品标题': 'Dual Magnet Clip-On Lashes', '产品类型': '', '标签': ''},
        {'产品标题': 'Sandwich Magnetic Lash No Liner', '产品类型': '', '标签': ''},
        
        # 其他睫毛（美容院专用）
        {'产品标题': 'Professional Salon Extension 0.03mm', '产品类型': '', '标签': ''},
        {'产品标题': 'Classic Single Extension Tray', '产品类型': '', '标签': ''},
        
        # 应该被排除的
        {'产品标题': 'Press-On Nails Set', '产品类型': '', '标签': ''},
        {'产品标题': 'Hair Extension Weave', '产品类型': '', '标签': ''},
    ]
    
    print("🧪 分类器测试 v4.0")
    print("=" * 80)
    
    for i, case in enumerate(test_cases, 1):
        result = classifier.classify_full(case)
        print(f"\n案例 {i}: {case['产品标题'][:45]}")
        print(f"  技术: {result['技术分类']:12} (置信度: {result['技术置信度']}) [{result['技术匹配词']}]")
        print(f"  风格: {result['风格分类']:12} (置信度: {result['风格置信度']})")
        if result['状态'] == '已排除':
            print(f"  ⚠️  已排除: {result['排除原因']}")
    
    print("\n" + "=" * 80)
    print("✅ 测试完成")


if __name__ == '__main__':
    import sys
    
    if len(sys.argv) > 1:
        # 处理 CSV
        input_csv = sys.argv[1]
        output_csv = sys.argv[2] if len(sys.argv) > 2 else None
        process_csv(input_csv, output_csv)
    else:
        # 运行测试
        test_classifier()
