#!/bin/bash
# ================================================================================
# 🎀 UniBeauty Workflow Phase 1 - 一键完整流程
#
# 四步：产品图抓取 → 数据增强 → 产品图筛选 → HTML 完整呈现
#
# 用法（在「更新版shopify查找脚本」目录下执行）：
#   bash workflow_phase1.sh
#   bash workflow_phase1.sh /path/to/其它目标.csv
# ================================================================================

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# ------------------------------------------------------------------------------
# 抓取目标：第一阶段的输入，即「要抓哪些品牌」的列表
# 默认使用同目录下的 url_check_results.csv；也可通过参数传入其它 CSV。
# ------------------------------------------------------------------------------
CRAWL_TARGET_CSV="url_check_results.csv"
URL_CSV="${1:-$CRAWL_TARGET_CSV}"

echo ""
echo "═══════════════════════════════════════════════════════════════"
echo "🎀 UniBeauty Workflow Phase 1"
echo "═══════════════════════════════════════════════════════════════"
echo ""
echo "抓取目标: $URL_CSV"
echo "         （即本阶段要抓取的品牌列表；未传参时使用默认: $CRAWL_TARGET_CSV）"
echo ""

# ------------------------------------------------------------------------------
# Step 1/4: 产品图抓取（无下载，只抓 URL）
# ------------------------------------------------------------------------------
echo "═══════════════════════════════════════════════════════════════"
echo "📌 Step 1/4: 产品图抓取"
echo "═══════════════════════════════════════════════════════════════"
echo ""

if [ ! -f "$URL_CSV" ]; then
    echo "❌ 找不到抓取目标文件: $URL_CSV"
    echo "   请将 $CRAWL_TARGET_CSV 放在当前目录，或传入路径："
    echo "   bash workflow_phase1.sh /path/to/$CRAWL_TARGET_CSV"
    exit 1
fi

python3 smart_scraper_v6_fixed_no_download.py "$URL_CSV"
if [ $? -ne 0 ]; then
    echo "❌ Step 1 失败"
    exit 1
fi

if [ ! -f "products_classified.csv" ]; then
    echo "❌ 未生成 products_classified.csv"
    exit 1
fi
echo "✅ Step 1 完成 → products_classified.csv"
echo ""

# ------------------------------------------------------------------------------
# Step 2/4: 数据增强（为仪表板补充 产品图片 / 产品链接）
# ------------------------------------------------------------------------------
echo "═══════════════════════════════════════════════════════════════"
echo "📌 Step 2/4: 数据增强"
echo "═══════════════════════════════════════════════════════════════"
echo ""

python3 products_classified_enrich_for_dashboard.py products_classified.csv
if [ $? -ne 0 ]; then
    echo "❌ Step 2 失败"
    exit 1
fi

if [ ! -f "products_classified_for_dashboard.csv" ]; then
    echo "❌ 未生成 products_classified_for_dashboard.csv"
    exit 1
fi
echo "✅ Step 2 完成 → products_classified_for_dashboard.csv"
echo ""

# ------------------------------------------------------------------------------
# Step 3/4: 产品图筛选 + HTML 生成（去重 / 无图剔除 / 预筛选 / 生成面板）
# ------------------------------------------------------------------------------
echo "═══════════════════════════════════════════════════════════════"
echo "📌 Step 3/4: 产品图筛选 + 生成仪表板"
echo "═══════════════════════════════════════════════════════════════"
echo ""

python3 advanced_filter_dashboard_v3.py products_classified_for_dashboard.csv
if [ $? -ne 0 ]; then
    echo "❌ Step 3 失败"
    exit 1
fi

if [ ! -f "products_advanced_filter.html" ]; then
    echo "❌ 未生成 products_advanced_filter.html"
    exit 1
fi
echo "✅ Step 3 完成 → products_advanced_filter.html"
echo ""

# ------------------------------------------------------------------------------
# Step 4/4: 完成
# ------------------------------------------------------------------------------
echo "═══════════════════════════════════════════════════════════════"
echo "✅ Step 4/4: 流程完成"
echo "═══════════════════════════════════════════════════════════════"
echo ""
echo "输出文件："
echo "  • products_classified.csv               （抓取结果）"
echo "  • products_classified_for_dashboard.csv （增强后，供仪表板）"
echo "  • products_advanced_filter.html         （筛选面板，用浏览器打开）"
echo "  • products_prefiltered_excluded.csv    （被预筛选掉的产品，可选查看）"
echo ""
echo "请用浏览器打开仪表板："
echo "  open products_advanced_filter.html"
echo ""
echo "在面板中可：筛选、删除、改标签、导出当前品牌 / 导出全部 CSV。"
echo ""
