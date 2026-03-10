#!/bin/bash
# ================================================================================
# 🎀 Workflow Phase 3 - 整理与交接（主表 + 产品编码 + MiniMax 输入 + 可选新品展示）
#
# 输入：Phase 1 面板里筛选后导出的 CSV（如 products_final_filtered.csv）。
# 步骤：生成主表 → 填产品编码 → 生成给 MiniMax 的输入表 → 可选生成新品展示。
#
# 用法（在「更新版shopify查找脚本」目录下执行）：
#   bash workflow_phase3.sh 你在面板里导出的.csv
#   bash workflow_phase3.sh 你在面板里导出的.csv 20260208
#   bash workflow_phase3.sh 你在面板里导出的.csv 20260208 --showcase
# ================================================================================

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

INPUT="${1:-}"
SCRAPE_DATE=""
DO_SHOWCASE=""
EXPORT_ALL=""
if [ "$2" = "--showcase" ]; then
    DO_SHOWCASE=1
elif [ "$2" = "--all" ]; then
    EXPORT_ALL=1
elif [ -n "$2" ] && [ "$2" != "--showcase" ] && [ "$2" != "--all" ]; then
    SCRAPE_DATE="$2"
fi
if [ "$3" = "--showcase" ]; then DO_SHOWCASE=1; fi
if [ "$3" = "--all" ]; then EXPORT_ALL=1; fi
if [ "$4" = "--showcase" ]; then DO_SHOWCASE=1; fi
if [ "$4" = "--all" ]; then EXPORT_ALL=1; fi

if [ -z "$INPUT" ]; then
    echo ""
    echo "用法: bash workflow_phase3.sh <面板导出的.csv> [抓取日期YYYYMMDD] [--showcase]"
    echo ""
    echo "  面板导出的 CSV：在 products_advanced_filter.html 里筛选后点击「导出 CSV」得到的文件。"
    echo "  抓取日期：可选，用于产品编码批次（如 20260208）。不传则按主表「创建时间」推导。"
    echo "  --showcase：可选，同时生成近 90 天新品展示。"
    echo "  --all：可选，给 MiniMax 的表导出「全部行」（面板最终筛选出的整表都需做背景删除时用）。"
    echo ""
    echo "示例:"
    echo "  bash workflow_phase3.sh products_final_filtered.csv"
    echo "  bash workflow_phase3.sh \"\$(ls ~/Downloads/products_final_filtered*.csv | tail -1)\" 20260208 --all"
    echo ""
    exit 1
fi

if [ ! -f "$INPUT" ]; then
    echo "❌ 找不到文件: $INPUT"
    exit 1
fi

MAIN_CSV="products_for_minimax.csv"
MINIMAX_INPUT="for_minimax_input.csv"

echo ""
echo "═══════════════════════════════════════════════════════════════"
echo "🎀 Workflow Phase 3 - 整理与交接"
echo "═══════════════════════════════════════════════════════════════"
echo ""
echo "输入: $INPUT"
echo "主表: $MAIN_CSV"
echo "MiniMax 输入表: $MINIMAX_INPUT"
echo ""

# ------------------------------------------------------------------------------
# Step 1: 从面板导出 CSV 生成主表（产品编码、处理后图片URL 为空）
# ------------------------------------------------------------------------------
echo "═══════════════════════════════════════════════════════════════"
echo "📌 Step 1/3: 生成主表"
echo "═══════════════════════════════════════════════════════════════"
echo ""

python3 export_for_minimax.py "$INPUT" "$MAIN_CSV"
if [ $? -ne 0 ]; then
    echo "❌ Step 1 失败"
    exit 1
fi
echo ""

# ------------------------------------------------------------------------------
# Step 2: 填产品编码（可选传入抓取日期）
# ------------------------------------------------------------------------------
echo "═══════════════════════════════════════════════════════════════"
echo "📌 Step 2/3: 填产品编码"
echo "═══════════════════════════════════════════════════════════════"
echo ""

if [ -n "$SCRAPE_DATE" ] && [ "$SCRAPE_DATE" != "--showcase" ]; then
    python3 assign_product_codes.py "$MAIN_CSV" "$MAIN_CSV" "$SCRAPE_DATE"
else
    python3 assign_product_codes.py "$MAIN_CSV" "$MAIN_CSV"
fi
if [ $? -ne 0 ]; then
    echo "❌ Step 2 失败"
    exit 1
fi
echo ""

# ------------------------------------------------------------------------------
# Step 3: 生成给 MiniMax 的输入表
# ------------------------------------------------------------------------------
echo "═══════════════════════════════════════════════════════════════"
echo "📌 Step 3/3: 生成 MiniMax 输入表"
echo "═══════════════════════════════════════════════════════════════"
echo ""

if [ -n "$EXPORT_ALL" ]; then
    python3 export_for_minimax_input.py "$MAIN_CSV" "$MINIMAX_INPUT" --all
else
    python3 export_for_minimax_input.py "$MAIN_CSV" "$MINIMAX_INPUT"
fi
if [ $? -ne 0 ]; then
    echo "❌ Step 3 失败"
    exit 1
fi
echo ""

# ------------------------------------------------------------------------------
# Step 4（可选）: 新品展示
# ------------------------------------------------------------------------------
if [ -n "$DO_SHOWCASE" ]; then
    echo "═══════════════════════════════════════════════════════════════"
    echo "📌 Step 4（可选）: 近 90 天新品展示"
    echo "═══════════════════════════════════════════════════════════════"
    echo ""
    python3 build_new_product_showcase.py "$MAIN_CSV" 90
    echo ""
fi

# ------------------------------------------------------------------------------
# 完成
# ------------------------------------------------------------------------------
echo "═══════════════════════════════════════════════════════════════"
echo "✅ Phase 3 完成"
echo "═══════════════════════════════════════════════════════════════"
echo ""
echo "输出："
echo "  • $MAIN_CSV           （主表，产品编码已填）"
echo "  • $MINIMAX_INPUT      （给 MiniMax 的输入表）"
if [ -n "$DO_SHOWCASE" ]; then
    echo "  • showcase_new_products.html"
    echo "  • showcase_new_products.for_google_sheets.csv"
fi
echo ""
echo "下一步：将 $MINIMAX_INPUT 交给 MiniMax 做图片处理。"
echo ""
