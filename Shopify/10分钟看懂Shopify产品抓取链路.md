# 10分钟看懂 Shopify 产品抓取链路

这份文档是给第一次接手这个项目的同事看的。目标不是讲所有细节，而是用最短时间说明这套系统在做什么、怎么跑、每个阶段产出什么。

## 这套系统解决什么问题

它的核心目标是：

1. 从品牌名单里筛出可抓取的 Shopify 或相关电商站点
2. 抓取产品与图片链接
3. 用 HTML 面板做人工筛选和修正
4. 生成可交付主表、MiniMax 图片处理输入表、Google Drive 归档资料

适用场景主要是：

- 假睫毛品牌新品监控
- 品牌产品资料沉淀
- 图片处理与资料库归档
- 邮件开发或展示页素材准备

## 一条主线看完整流程

### 第 1 步：准备品牌输入表

常见输入文件：

- [`品牌上传信息表格.csv`](../shopify最新产品/品牌上传信息表格.csv)
- [`爬虫目标网站_上传模板.csv`](../shopify最新产品/爬虫目标网站_上传模板.csv)
- [`定时待抓品牌.csv`](../shopify最新产品/定时待抓品牌.csv)

这些表里通常会提供品牌名、官网链接、地区或备注信息，作为抓取起点。

### 第 2 步：Phase 0 先筛站，不直接抓

这一阶段先判断站点值不值得抓、能不能抓。

主要脚本：

- [`workflow_phase0.sh`](../shopify最新产品/workflow_phase0.sh)
- [`phase0_valid_brands.py`](../shopify最新产品/phase0_valid_brands.py)
- [`check_brand_links_any_platform.py`](../shopify最新产品/check_brand_links_any_platform.py)
- [`check_shopify_status.py`](../shopify最新产品/check_shopify_status.py)

这一阶段的目标是把原始品牌表变成“有效站点清单”。

典型输出：

- [`url_check_results.csv`](../shopify最新产品/url_check_results.csv)
- [`澳新_有效店铺.csv`](../shopify最新产品/澳新_有效店铺.csv)

### 第 3 步：Phase 1 抓产品并生成人工筛选面板

这一阶段是主生产链路。

主要脚本：

- [`workflow_phase1.sh`](../shopify最新产品/workflow_phase1.sh)
- [`smart_scraper_v6_fixed_no_download.py`](../shopify最新产品/smart_scraper_v6_fixed_no_download.py)
- [`lash_classifier_v4.py`](../shopify最新产品/lash_classifier_v4.py)
- [`image_url_filter.py`](../shopify最新产品/image_url_filter.py)
- [`advanced_filter_dashboard_v3.py`](../shopify最新产品/advanced_filter_dashboard_v3.py)

这里会完成几件事：

1. 抓产品基础信息
2. 抓图片 URL
3. 给产品打分类标签
4. 过滤低质量图片链接
5. 生成 HTML 面板供人工复核

典型输出：

- [`products_classified_for_dashboard.csv`](../shopify最新产品/products_classified_for_dashboard.csv)
- [`products_advanced_filter.html`](../shopify最新产品/products_advanced_filter.html)

### 第 4 步：人工筛选

系统不是完全自动决策，HTML 面板是关键人工干预点。

这里通常会做：

- 删除无效产品
- 修正标签
- 检查图片质量
- 选择最终保留产品

如果对外介绍这套系统，这一步要重点强调：它不是单纯爬虫，而是“自动抓取 + 人工质检”的半自动工作流。

### 第 5 步：Phase 3 生成交付表和产品编码

主要脚本：

- [`workflow_phase3.sh`](../shopify最新产品/workflow_phase3.sh)
- [`assign_product_codes.py`](../shopify最新产品/assign_product_codes.py)
- [`build_new_product_showcase.py`](../shopify最新产品/build_new_product_showcase.py)

这一步会把前面筛好的结果整理成可交付格式。

典型输出：

- [`products_for_minimax.csv`](../shopify最新产品/products_for_minimax.csv)
- [`products_for_minimax_from_final_filtered.csv`](../shopify最新产品/products_for_minimax_from_final_filtered.csv)
- [`for_minimax_input.csv`](../shopify最新产品/for_minimax_input.csv)
- [`showcase_new_products.html`](../shopify最新产品/showcase_new_products.html)

### 第 6 步：图片处理和 Google Drive 上传

图片处理后的结果可以进入 Drive 资料库，供后续检索、展示或交付使用。

主要脚本：

- [`upload_images_to_drive.py`](../shopify最新产品/upload_images_to_drive.py)
- [`upload_to_drive.py`](../shopify最新产品/谷歌图片下载minimax生图处理/upload_to_drive.py)
- [`从CSV上传MiniMax_clean图到Drive.py`](../shopify最新产品/谷歌图片下载minimax生图处理/从CSV上传MiniMax_clean图到Drive.py)

相关说明：

- [`Google_Drive凭证配置说明.md`](../shopify最新产品/Google_Drive凭证配置说明.md)
- [`谷歌图片下载minimax生图处理/README.md`](../shopify最新产品/谷歌图片下载minimax生图处理/README.md)

## 最常用的 5 个文件

如果新同事时间很少，先看这 5 个：

1. [`workflow_run.sh`](../shopify最新产品/workflow_run.sh)
2. [`workflow_phase0.sh`](../shopify最新产品/workflow_phase0.sh)
3. [`workflow_phase1.sh`](../shopify最新产品/workflow_phase1.sh)
4. [`workflow_phase3.sh`](../shopify最新产品/workflow_phase3.sh)
5. [`完整工作流说明.md`](../shopify最新产品/完整工作流说明.md)

## 一句话理解各阶段

| 阶段 | 一句话说明 |
| --- | --- |
| Phase 0 | 先筛掉不能抓、没价值或不可访问的站点。 |
| Phase 1 | 抓产品、做增强、生成 HTML 面板给人筛。 |
| Phase 3 | 把最终结果整理成交付表、编码表和展示素材。 |
| Drive 上传 | 把图片和资料归档到 Google Drive，方便团队共用。 |

## 对外介绍时建议怎么说

可以直接这样描述这套系统：

> 这是一个面向 Shopify 假睫毛品牌的半自动产品采集与整理系统。它先筛选可抓取品牌，再抓取产品和图片链接，生成人工筛选面板，最后输出可交付主表、图片处理输入表和 Google Drive 资料库文件。

## 注意事项

- 目录中包含本地凭证和运行配置，不适合全部直接外发。
- 对外共享时，优先共享本目录说明和主流程脚本，不要共享敏感凭证文件。
- 历史归档模块 `unibeauty_v2/` 不是当前主链路，通常只作参考。

## 下一步阅读

看完这页后，建议顺着下面顺序继续：

1. [`README.md`](./README.md)
2. [`完整工作流说明.md`](../shopify最新产品/完整工作流说明.md)
3. [`WORKFLOW_PHASE0.md`](../shopify最新产品/WORKFLOW_PHASE0.md)
4. [`WORKFLOW_PHASE3.md`](../shopify最新产品/WORKFLOW_PHASE3.md)
