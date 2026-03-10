# WooCommerce 抓取规则与输出说明

## 设计原则

- **与 Shopify 同结构**：图片抓取结果、CSV 列、HTML 预览、Product 呈现与 Shopify 完全一致，下游 Dashboard / MiniMax / 邮件流程无需区分平台。
- **平台自动识别**：对每个品牌先请求 `products.json`（Shopify），失败则按 WooCommerce 规则抓取。

## WooCommerce 抓取规则

### 1. 优先：Store API（公开、无需密钥）

- **端点**：`GET https://{域名}/wp-json/wc/store/v1/products`
- **特点**：WooCommerce 官方 Store API，返回 JSON（id、name、slug、permalink、prices、images 等）。
- **适配**：脚本将每条产品归一为与 Shopify 相同结构（title、handle、images、variants、价格等），并保留 `permalink` 作为「产品链接」。

### 2. 兜底：HTML 解析（主题差异大时）

- **入口页**：依次尝试 `/shop/`、`/shop`、`/?post_type=product`、`/products/`。
- **产品链接**：从页面中提取 `/product/{slug}/` 或带 `post_type=product` 的链接。
- **详情页解析**：
  - 标题：`<h1 class="product_title">` 或 `og:title`
  - 价格：`<span class="amount">` 或 `<p class="price">`
  - 图片：`data-large_image`、`data-src`、`.woocommerce-product-gallery` 内 img，或 `og:image`
- **说明**：不同主题类名可能不同，当前规则覆盖常见默认/流行主题；若某站结构特殊，可考虑单独规则或手动补数据。

## 输出与 Shopify 一致

| 项目       | 说明 |
|------------|------|
| **CSV**    | 同一份 `products_classified.csv`，列完全一致（品牌、图片URL、产品链接、产品标题、价格、Handle、平台 等）。 |
| **产品链接** | Shopify：`https://{域名}/products/{handle}`；WooCommerce：API/HTML 中的 `permalink`（如 `https://{域名}/product/{slug}/`）。 |
| **平台列** | 新增列「平台」，值为 `Shopify` 或 `WooCommerce`，便于筛选与统计。 |
| **HTML 预览** | `advanced_filter_dashboard_v3.py`、`products_classified_enrich_for_dashboard.py` 等照常使用，同一套 HTML 与 product 呈现。 |
| **后续流程** | 导出 MiniMax、发邮件等均以同一 CSV 结构为准，无需按平台分支。 |

## 使用方式

与仅用 Shopify 时相同，只需提供含「品牌名」「域名」的 CSV（如 `url_check_results.csv` 或 `品牌库_有效链接.xlsx` 导出为 CSV）：

```bash
python3 smart_scraper_v6_fixed_no_download.py url_check_results.csv
```

脚本会自动对每个域名：先试 Shopify，再试 WooCommerce Store API，再试 WooCommerce HTML；抓到的产品统一写入 `products_classified.csv`，并标注「平台」。

## 依赖

- 无新增依赖；仍为 `requests`、`pandas`、`lash_classifier_v4` 等现有环境。
