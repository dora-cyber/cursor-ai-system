#!/bin/bash
# ================================================================================
# 🎀 完整工作流一键运行：Phase 0（品牌有效性筛查）→ Phase 1（抓取 + 仪表板）
#
# 你只需：上传一张「品牌表」（CSV/Excel），然后执行本脚本一次。
# 脚本会先筛出有效 Shopify 品牌，再自动跑完 Phase 1（产品抓取、数据增强、筛选面板）。
#
# 用法（在「更新版shopify查找脚本」目录下执行）：
#   bash workflow_run.sh 你的品牌表.csv
#   bash workflow_run.sh 你的品牌表.xlsx
#
# 可选：只跑 Phase 0 不接 Phase 1（仅筛查有效品牌）
#   bash workflow_run.sh 你的品牌表.csv --phase0-only
#
# 可选：测试时只处理前 N 行
#   bash workflow_run.sh 你的品牌表.csv --max-rows 20
# ================================================================================

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

INPUT=""
PHASE0_ONLY=""
EXTRA_PHASE0=()

# 解析参数：第一个非选项参数为输入文件，其余为 Phase 0 可选参数
while [ -n "$1" ]; do
    case "$1" in
        --phase0-only)
            PHASE0_ONLY=1
            shift
            ;;
        --max-rows)
            EXTRA_PHASE0+=(--max-rows "$2")
            shift 2
            ;;
        -*)
            echo "未知选项: $1"
            shift
            ;;
        *)
            if [ -z "$INPUT" ]; then
                INPUT="$1"
            else
                EXTRA_PHASE0+=("$1")
            fi
            shift
            ;;
    esac
done

if [ -z "$INPUT" ]; then
    echo ""
    echo "用法: bash workflow_run.sh <你的品牌表.csv 或 .xlsx> [选项]"
    echo ""
    echo "  品牌表需含「品牌名」+「域名/官网/url」等列。"
    echo ""
    echo "选项:"
    echo "  --phase0-only    只跑 Phase 0（筛查有效品牌），不跑 Phase 1"
    echo "  --max-rows N     仅处理前 N 行（测试用）"
    echo ""
    echo "示例:"
    echo "  bash workflow_run.sh 品牌列表.csv"
    echo "  bash workflow_run.sh 品牌列表.csv --max-rows 10"
    echo "  bash workflow_run.sh 品牌列表.csv --phase0-only"
    echo ""
    exit 1
fi

if [ ! -f "$INPUT" ]; then
    echo "❌ 找不到文件: $INPUT"
    exit 1
fi

VALID_CSV="phase0_valid_brands.csv"

echo ""
echo "═══════════════════════════════════════════════════════════════"
echo "🎀 完整工作流：Phase 0 → Phase 1"
echo "═══════════════════════════════════════════════════════════════"
echo ""
echo "输入表: $INPUT"
echo ""

# ------------------------------------------------------------------------------
# Phase 0：品牌链接有效性筛查（是否为 Shopify、是否可访问）
# ------------------------------------------------------------------------------
echo "═══════════════════════════════════════════════════════════════"
echo "📌 Phase 0：品牌有效性筛查（检查是否为 Shopify）"
echo "═══════════════════════════════════════════════════════════════"
echo ""

python3 phase0_valid_brands.py "$INPUT" -o "$VALID_CSV" "${EXTRA_PHASE0[@]}"

if [ ! -f "$VALID_CSV" ]; then
    echo "❌ Phase 0 未产出有效品牌表: $VALID_CSV"
    exit 1
fi

# 检查是否有有效品牌（至少除表头外有一行）
VALID_COUNT=$(tail -n +2 "$VALID_CSV" 2>/dev/null | grep -c . 2>/dev/null || echo 0)
[ -z "$VALID_COUNT" ] && VALID_COUNT=0
if [ "$VALID_COUNT" -eq 0 ]; then
    echo ""
    echo "⚠️ Phase 0 未筛出任何有效品牌，跳过 Phase 1。"
    echo "   请检查输入表或 phase0_failed.csv / phase0_summary.txt。"
    exit 0
fi

echo "✅ Phase 0 完成，有效品牌数: $VALID_COUNT"
echo ""

if [ -n "$PHASE0_ONLY" ]; then
    echo "已设置 --phase0-only，仅跑 Phase 0，不执行 Phase 1。"
    echo "若要跑 Phase 1，可手动执行: bash workflow_phase1.sh $VALID_CSV"
    echo ""
    exit 0
fi

# ------------------------------------------------------------------------------
# Phase 1：产品抓取 → 数据增强 → 筛选面板
# ------------------------------------------------------------------------------
echo "═══════════════════════════════════════════════════════════════"
echo "📌 Phase 1：产品抓取 + 数据增强 + 仪表板"
echo "═══════════════════════════════════════════════════════════════"
echo ""

bash workflow_phase1.sh "$VALID_CSV"

echo ""
echo "═══════════════════════════════════════════════════════════════"
echo "✅ 完整工作流执行完毕"
echo "═══════════════════════════════════════════════════════════════"
echo ""
echo "输出摘要："
echo "  Phase 0: $VALID_CSV （有效品牌）"
echo "           phase0_failed.csv / phase0_summary.txt （未通过与汇总）"
echo "  Phase 1: products_classified.csv"
echo "           products_classified_for_dashboard.csv"
echo "           products_advanced_filter.html （筛选面板，用浏览器打开）"
echo ""
echo "打开仪表板: open products_advanced_filter.html"
echo ""
