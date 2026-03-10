#!/bin/bash

# ================================================================================
# 🎀 UniBeauty Phase 1 工作流自动化脚本 (修复版)
# 
# 一阶段完整流程：
#   Step 1: 爬虫 → 获取 products_classified.csv + processed_images/
#   Step 2: 高级筛选面板 → 生成 HTML 供人工筛选
#   Step 3: 用户在浏览器中筛选 → 导出 products_final_filtered.csv
#   Step 4: 可选处理 → 同步、标记、生成预览等
#
# 使用方法：
#   bash phase1_workflow.sh url_check_results.csv
#   bash phase1_workflow.sh url_check_results.csv --skip-optional
#   bash phase1_workflow.sh url_check_results.csv --max-brands 10
#
# ================================================================================

set -e  # 任何错误都停止

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

# ================================================================================
# 配置
# ================================================================================

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
URL_CSV="${1:-url_check_results.csv}"
MAX_BRANDS=""
QUALITY_THRESHOLD=""

# 检查参数
if [[ "$URL_CSV" == "--"* ]]; then
    echo -e "${RED}❌ 请提供输入CSV文件${NC}"
    echo ""
    echo "用法: bash phase1_workflow.sh url_check_results.csv [选项]"
    echo ""
    echo "选项:"
    echo "  --skip-optional      跳过可选处理步骤"
    echo "  --max-brands N       限制爬虫品牌数（用于测试）"
    echo "  --quality-threshold N 质量评分阈值（默认80）"
    echo ""
    exit 1
fi

# 解析其他参数
for arg in "${@:2}"; do
    case "$arg" in
        --max-brands)
            MAX_BRANDS="${arg#*=}"
            ;;
        --quality-threshold)
            QUALITY_THRESHOLD="${arg#*=}"
            ;;
    esac
done

# ================================================================================
# 函数定义
# ================================================================================

print_header() {
    echo ""
    echo -e "${CYAN}═══════════════════════════════════════════════════════════════${NC}"
    echo -e "${CYAN}$1${NC}"
    echo -e "${CYAN}═══════════════════════════════════════════════════════════════${NC}"
    echo ""
}

print_step() {
    echo -e "${BLUE}→ $1${NC}"
}

print_success() {
    echo -e "${GREEN}✅ $1${NC}"
}

print_error() {
    echo -e "${RED}❌ $1${NC}"
}

print_warning() {
    echo -e "${YELLOW}⚠️  $1${NC}"
}

check_file() {
    if [ ! -f "$1" ]; then
        print_error "找不到文件: $1"
        exit 1
    fi
}

check_python_script() {
    # 尝试在当前目录或上级目录找脚本
    if [ -f "$SCRIPT_DIR/$1" ]; then
        echo "$SCRIPT_DIR/$1"
    elif [ -f "./$1" ]; then
        echo "./$1"
    elif [ -f "/mnt/user-data/uploads/$1" ]; then
        echo "/mnt/user-data/uploads/$1"
    else
        echo ""
    fi
}

# ================================================================================
# 主流程
# ================================================================================

print_header "🎀 UniBeauty Phase 1 - 爬虫 & 高级筛选工作流"

echo -e "${CYAN}📋 配置信息:${NC}"
echo "  输入CSV: $URL_CSV"
echo "  限制品牌数: ${MAX_BRANDS:-无限制}"
echo "  质量阈值: ${QUALITY_THRESHOLD:-默认(80)}"
echo ""

# ================================================================================
# Step 1: 检查依赖和输入文件
# ================================================================================

print_header "📋 Step 1: 检查依赖和输入文件"

print_step "检查输入文件..."
check_file "$URL_CSV"
print_success "找到输入文件: $URL_CSV"

print_step "检查Python依赖..."
python3 -c "import pandas, requests, cv2, PIL, numpy" 2>/dev/null && \
    print_success "核心Python包已安装" || \
    print_warning "请确保已安装: pandas, requests, cv2, PIL, numpy"

# ================================================================================
# Step 2: 运行爬虫
# ================================================================================

print_header "🕷️  Step 2: 运行爬虫爬取产品数据"

SCRAPER_SCRIPT=$(check_python_script "smart_scraper_v6_smart_images.py")
if [ -z "$SCRAPER_SCRIPT" ]; then
    print_error "找不到爬虫脚本: smart_scraper_v6_smart_images.py"
    echo "      请确保脚本在当前目录或 /mnt/user-data/uploads 目录中"
    exit 1
fi

print_step "爬虫脚本: $SCRAPER_SCRIPT"

SCRAPER_CMD="python3 $SCRAPER_SCRIPT $URL_CSV"
[ -n "$MAX_BRANDS" ] && SCRAPER_CMD="$SCRAPER_CMD --max-brands $MAX_BRANDS"
[ -n "$QUALITY_THRESHOLD" ] && SCRAPER_CMD="$SCRAPER_CMD --quality-threshold $QUALITY_THRESHOLD"

echo ""
print_step "执行命令: $SCRAPER_CMD"
echo ""

if eval "$SCRAPER_CMD"; then
    print_success "爬虫执行完成"
else
    print_error "爬虫执行失败"
    exit 1
fi

# 检查输出文件
if [ ! -f "products_classified.csv" ]; then
    print_error "找不到爬虫输出: products_classified.csv"
    exit 1
fi

if [ ! -d "processed_images" ]; then
    print_error "找不到爬虫输出: processed_images 目录"
    exit 1
fi

echo ""
print_success "爬虫输出文件:"
echo "   📄 products_classified.csv"
echo "   📁 processed_images/"
echo ""

# ================================================================================
# Step 3: 生成高级筛选面板
# ================================================================================

print_header "🎛️  Step 3: 生成高级筛选面板"

DASHBOARD_SCRIPT=$(check_python_script "advanced_filter_dashboard_v3.py")
if [ -z "$DASHBOARD_SCRIPT" ]; then
    print_error "找不到高级筛选脚本: advanced_filter_dashboard_v3.py"
    exit 1
fi

print_step "筛选脚本: $DASHBOARD_SCRIPT"
print_step "执行命令: python3 $DASHBOARD_SCRIPT products_classified.csv"
echo ""

if python3 "$DASHBOARD_SCRIPT" products_classified.csv; then
    print_success "高级筛选面板生成完成"
else
    print_error "高级筛选面板生成失败"
    exit 1
fi

# 检查输出
if [ ! -f "products_advanced_filter.html" ]; then
    print_error "找不到输出: products_advanced_filter.html"
    exit 1
fi

echo ""
print_success "筛选面板输出文件:"
echo "   🌐 products_advanced_filter.html (交互式筛选面板)"
echo "   📄 products_prefiltered_excluded.csv (被预筛选的产品)"
echo ""

# ================================================================================
# Step 4: 提示用户进行手工筛选
# ================================================================================

print_header "👤 Step 4: 人工筛选"

echo -e "${YELLOW}请按以下步骤操作:${NC}"
echo ""
echo "  1️⃣  打开浏览器，浏览 products_advanced_filter.html 文件"
echo "     命令: open products_advanced_filter.html"
echo ""
echo "  2️⃣  在浏览器中进行以下操作:"
echo "     ✓ 查看每个产品的图片、标题、质量评分"
echo "     ✓ 删除不要的产品行（点击删除按钮）"
echo "     ✓ 删除整个品牌（如果该品牌的产品都不好）"
echo "     ✓ 修改标签（如果需要）"
echo "     ✓ 使用 Ctrl+Z 撤销误操作"
echo ""
echo "  3️⃣  完成筛选后，点击【导出 CSV】按钮"
echo "     • 会生成 products_final_filtered.csv 文件"
echo "     • 下载后放在当前目录"
echo ""
echo "  4️⃣  筛选完成后，继续执行此脚本的可选步骤"
echo "     或按 Ctrl+C 退出此脚本"
echo ""

read -p "👉 按 Enter 继续（或 Ctrl+C 退出）..." -t 5 || true

# ================================================================================
# Step 5: 完成 - 交接minimax处理图片
# ================================================================================

if [ ! -f "products_final_filtered.csv" ]; then
    print_warning "未找到 products_final_filtered.csv"
    echo "      请先完成人工筛选并导出CSV"
    exit 1
fi

print_header "✅ Step 5: 一阶段完成 - 交接minimax进行图片处理"

echo -e "${CYAN}一阶段工作已完成！${NC}\n"
echo "输出文件："
echo "  ✅ products_final_filtered.csv （清洁的产品数据）"
echo "  ✅ processed_images/ （爬虫下载的原始产品图片）\n"
echo "下一步："
echo "  👉 将以上文件交接给 minimax 进行处理"
echo "     • 背景移除"
echo "     • 着色处理"
echo "     • Logo添加"
echo ""

# ================================================================================
# 完成
# ================================================================================

print_header "✅ 一阶段工作流完成"

echo -e "${CYAN}📊 最终输出文件:${NC}"
echo ""
echo "  ✅ products_classified.csv"
echo "     爬虫完整输出，包含所有品牌的所有产品数据"
echo ""
echo "  ✅ processed_images/"
echo "     爬虫下载的原始产品图片"
echo ""
echo "  ✅ products_advanced_filter.html"
echo "     高级筛选面板（用于人工筛选）"
echo ""
echo "  ✅ products_final_filtered.csv 【关键输出】"
echo "     人工筛选后的清洁数据，已删除不需要的产品"
echo "     这是需要交接给minimax的核心文件"
echo ""

echo -e "${CYAN}🎯 下一步 - 交接给minimax:${NC}"
echo ""
echo "  将以下文件交接给minimax处理图片："
echo "    1. products_final_filtered.csv"
echo "    2. processed_images/ 目录"
echo ""
echo "  minimax负责："
echo "    • 背景移除（rembg）"
echo "    • 背景着色"
echo "    • Logo添加"
echo "    • 最终产品图片生成"
echo ""

print_header "一阶段工作流详细说明"

echo -e "${CYAN}💡 关键文件说明:${NC}"
echo ""
echo "  products_classified.csv"
echo "    • 爬虫获取的所有产品"
echo "    • 包含: 品牌、产品标题、图片URL、质量评分等"
echo "    • 行数: 通常 1000-5000+ 行"
echo ""
echo "  processed_images/"
echo "    • 爬虫下载的原始产品图片"
echo "    • 文件名格式: brand_product_id_hash.png"
echo "    • 大小: 取决于品牌数和图片数"
echo ""
echo "  products_advanced_filter.html"
echo "    • 交互式网页筛选面板"
echo "    • 功能:"
echo "      - 查看产品详情和图片预览"
echo "      - 删除不要的产品"
echo "      - 批量操作（删除品牌、修改标签等）"
echo "      - 撤销操作（Ctrl+Z）"
echo ""
echo "  products_final_filtered.csv"
echo "    • 您在筛选面板中手工筛选后导出的文件"
echo "    • 应该比 products_classified.csv 少一些产品"
echo "    • 作为下一步处理的输入"
echo ""

echo -e "${CYAN}🔧 故障排除:${NC}"
echo ""
echo "  Q: 爬虫很慢?"
echo "  A: 使用 --max-brands 限制品牌数: bash phase1_workflow.sh url_check_results.csv --max-brands 5"
echo ""
echo "  Q: 高级筛选面板打不开?"
echo "  A: 用浏览器直接打开: open products_advanced_filter.html"
echo ""
echo "  Q: 忘记导出CSV了?"
echo "  A: 重新打开 products_advanced_filter.html，点击【导出 CSV】按钮"
echo ""
echo "  Q: 需要重新筛选?"
echo "  A: 再次运行此脚本，它会重新生成 products_advanced_filter.html"
echo ""

echo ""
