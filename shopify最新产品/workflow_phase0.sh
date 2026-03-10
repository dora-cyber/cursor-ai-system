#!/bin/bash
# ================================================================================
# 🎀 Workflow Phase 0 - 链接真实有效性筛查（筛出有效品牌）
#
# 输入：你上传的表格（CSV 或 Excel），至少包含「品牌名」+「域名/官网/链接」。
# 输出：有效品牌表（phase0_valid_brands.csv），可直接作为 Phase 1 的输入。
#
# 用法（在「更新版shopify查找脚本」目录下执行）：
#   bash workflow_phase0.sh 你的品牌表.csv
#   bash workflow_phase0.sh 你的品牌表.xlsx
#   bash workflow_phase0.sh 你的品牌表.csv -o url_check_results.csv   # 直接产出 Phase 1 默认输入名
#   bash workflow_phase0.sh 你的品牌表.csv --max-rows 20               # 仅测前 20 行
# ================================================================================

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

INPUT="${1:-}"
if [ -z "$INPUT" ]; then
    echo ""
    echo "用法: bash workflow_phase0.sh <输入表格> [选项]"
    echo ""
    echo "  输入表格: CSV 或 Excel，需含「品牌名」+「域名/官网/url」等列。"
    echo ""
    echo "选项（传给 phase0_valid_brands.py）："
    echo "  -o, --output-valid FILE   有效品牌输出 CSV（默认: phase0_valid_brands.csv）"
    echo "  --output-failed FILE      未通过筛查的 CSV（默认: phase0_failed.csv）"
    echo "  --output-summary FILE     汇总文本（默认: phase0_summary.txt）"
    echo "  --timeout N               单次请求超时秒数（默认: 12）"
    echo "  --max-rows N              仅处理前 N 行（测试用）"
    echo ""
    echo "示例:"
    echo "  bash workflow_phase0.sh 品牌列表.csv"
    echo "  bash workflow_phase0.sh 品牌列表.csv -o url_check_results.csv"
    echo "  bash workflow_phase0.sh 品牌列表.csv --max-rows 10"
    exit 1
fi

shift || true
EXTRA_ARGS=("$@")

echo ""
echo "═══════════════════════════════════════════════════════════════"
echo "🎀 Workflow Phase 0 - 链接真实有效性筛查"
echo "═══════════════════════════════════════════════════════════════"
echo ""
echo "输入: $INPUT"
echo ""

if [ ! -f "$INPUT" ]; then
    echo "❌ 找不到文件: $INPUT"
    exit 1
fi

python3 phase0_valid_brands.py "$INPUT" "${EXTRA_ARGS[@]}"

echo ""
echo "═══════════════════════════════════════════════════════════════"
echo "✅ Phase 0 完成"
echo "═══════════════════════════════════════════════════════════════"
echo ""
echo "下一步：将「有效品牌表」作为 Phase 1 输入，例如："
echo "  bash workflow_phase1.sh phase0_valid_brands.csv"
echo ""
echo "若希望 Phase 1 默认读同一文件名，可先复制："
echo "  cp phase0_valid_brands.csv url_check_results.csv"
echo "  bash workflow_phase1.sh"
echo ""
