# Shopify 产品抓取资料总览

这个目录是给外部协作同事看的 GitHub 入口页，用来快速理解 `shopify最新产品/` 里的脚本、文档、模板和输出文件分别是做什么的。

实际源码和资料仍保存在原目录：

- [`shopify最新产品/`](../shopify最新产品/)

如果只想先快速看懂整条链路，先看这份短文档：

- [`10分钟看懂Shopify产品抓取链路.md`](./10分钟看懂Shopify产品抓取链路.md)

这样处理的原因很简单：保留现有脚本路径，不影响本地工作流，同时在 GitHub 上提供一个更容易阅读的 `Shopify` 入口。

## 主流程

标准链路如下：

1. 品牌表输入
2. Phase 0 筛出有效站点
3. Phase 1 抓取产品、增强数据、生成 HTML 面板
4. 人工筛选与导出
5. Phase 3 分配产品编码并生成 MiniMax 输入表
6. 图片处理、上传 Google Drive、同步展示或邮件侧使用

## A. 一键工作流脚本

| 文件 | 用途 |
| --- | --- |
| [`workflow_run.sh`](../shopify最新产品/workflow_run.sh) | 总入口脚本，一键串联 Phase 0 和 Phase 1，适合日常主流程启动。 |
| [`workflow_phase0.sh`](../shopify最新产品/workflow_phase0.sh) | 单独执行品牌筛查，把品牌表处理成有效站点清单。 |
| [`workflow_phase1.sh`](../shopify最新产品/workflow_phase1.sh) | 单独执行产品抓取链路，完成抓取、增强和高级 HTML 面板生成。 |
| [`workflow_phase3.sh`](../shopify最新产品/workflow_phase3.sh) | 单独执行交付链路，导出主表、分配产品编码、生成 MiniMax 输入表，并可选生成新品展示。 |
| [`phase1_workflow.sh`](../shopify最新产品/phase1_workflow.sh) | Phase 1 的历史兼容入口，主要用于兼容旧调用方式。 |

## B. 抓取与筛查核心脚本

| 文件 | 用途 |
| --- | --- |
| [`phase0_valid_brands.py`](../shopify最新产品/phase0_valid_brands.py) | 品牌有效性守门脚本，校验站点是否可用，并输出有效品牌列表。 |
| [`check_brand_links_any_platform.py`](../shopify最新产品/check_brand_links_any_platform.py) | 平台通用连通性检测，检查 Shopify、WooCommerce 等品牌链接是否可访问。 |
| [`check_shopify_status.py`](../shopify最新产品/check_shopify_status.py) | Shopify 专项健康检查，用于判断店铺是否为 Shopify 以及接口是否可读。 |
| [`stage1_valid_stores.py`](../shopify最新产品/stage1_valid_stores.py) | 阶段化筛站脚本，先筛出可抓取店铺再进入后续抓取。 |
| [`extract_scheduled_brands.py`](../shopify最新产品/extract_scheduled_brands.py) | 从品牌池中抽取待抓取品牌子集，常用于排程或定时任务。 |
| [`smart_scraper_v6_fixed_no_download.py`](../shopify最新产品/smart_scraper_v6_fixed_no_download.py) | 主生产抓取器，抓取产品和图片链接但不落地图像，速度快，适合主链路。 |
| [`smart_scraper_v6_smart_images.py`](../shopify最新产品/smart_scraper_v6_smart_images.py) | 带智能图片筛选策略的抓取器，用于更精细的图片质量路线。 |
| [`澳新_轻量抓取_平台上架.py`](../shopify最新产品/澳新_轻量抓取_平台上架.py) | 澳新品牌专用轻量抓取版本，用于快速输出平台上架格式 CSV。 |
| [`lash_classifier_v4.py`](../shopify最新产品/lash_classifier_v4.py) | 假睫毛产品分类引擎，对产品进行品类和标签识别。 |
| [`image_url_filter.py`](../shopify最新产品/image_url_filter.py) | 图片 URL 质量过滤器，用于剔除低价值图链，提升后续处理质量。 |
| [`test_auth.py`](../shopify最新产品/test_auth.py) | 认证排障工具，常用于 Drive 或第三方接口鉴权测试。 |

## C. HTML 面板与可视化脚本

| 文件 | 用途 |
| --- | --- |
| [`advanced_filter_dashboard_v3.py`](../shopify最新产品/advanced_filter_dashboard_v3.py) | 主操作面板生成器，生成可筛选、可删除、可改标签、可导出的高级 HTML 页面。 |
| [`澳新_生成HTML面板.py`](../shopify最新产品/澳新_生成HTML面板.py) | 澳新专用轻量版 HTML 面板生成器。 |
| [`build_new_product_showcase.py`](../shopify最新产品/build_new_product_showcase.py) | 新品展示页生成器，可生成新品展示页面和相关交付素材。 |

## D. Google Drive 上传脚本

| 文件 | 用途 |
| --- | --- |
| [`upload_images_to_drive.py`](../shopify最新产品/upload_images_to_drive.py) | 通用主上传脚本，从 CSV 读取图片 URL，内存下载后上传到 Google Drive，并按品牌分目录。 |
| [`upload_to_drive.py`](../shopify最新产品/谷歌图片下载minimax生图处理/upload_to_drive.py) | OAuth 上传主脚本，上传到 Drive 并生成上传日志和 URL 映射表。 |
| [`upload_资料库到Drive.py`](../shopify最新产品/谷歌图片下载minimax生图处理/upload_资料库到Drive.py) | 把本地资料库整目录迁移到 Drive，并尽量保留目录结构。 |
| [`从CSV上传MiniMax_clean图到Drive.py`](../shopify最新产品/谷歌图片下载minimax生图处理/从CSV上传MiniMax_clean图到Drive.py) | 从多个品牌 CSV 读取 clean 图链接并批量上传 Drive。 |
| [`下载Velour_clean图并上传Drive.py`](../shopify最新产品/谷歌图片下载minimax生图处理/下载Velour_clean图并上传Drive.py) | Velour 品牌专项流程脚本，处理 clean 图下载与上传。 |

## E. 工作流与策略文档

| 文件 | 用途 |
| --- | --- |
| [`完整工作流说明.md`](../shopify最新产品/完整工作流说明.md) | Phase 0 到 Phase 4 的总流程地图，适合作为整体入门说明。 |
| [`WORKFLOW_PHASE0.md`](../shopify最新产品/WORKFLOW_PHASE0.md) | Phase 0 的详细执行说明。 |
| [`WORKFLOW_PHASE3.md`](../shopify最新产品/WORKFLOW_PHASE3.md) | Phase 3 的详细执行说明。 |
| [`脚本关系与MiniMax配合说明.md`](../shopify最新产品/脚本关系与MiniMax配合说明.md) | 各脚本之间的依赖关系，以及与 MiniMax 的衔接方式。 |
| [`新品展示_Dashboard_Google方案.md`](../shopify最新产品/新品展示_Dashboard_Google方案.md) | 新品展示页和 Google 侧展示方案说明。 |
| [`品牌上传表格_使用说明.md`](../shopify最新产品/品牌上传表格_使用说明.md) | 品牌主表的填写和上传规范。 |
| [`产品图片筛选逻辑说明.md`](../shopify最新产品/产品图片筛选逻辑说明.md) | 图片筛选标准和过滤逻辑说明。 |
| [`WooCommerce抓取说明.md`](../shopify最新产品/WooCommerce抓取说明.md) | WooCommerce 站点抓取的注意事项。 |
| [`新旧图片一一对应实现说明.md`](../shopify最新产品/新旧图片一一对应实现说明.md) | 新旧图片映射逻辑说明。 |
| [`双向跳转与一一对应说明.md`](../shopify最新产品/双向跳转与一一对应说明.md) | 双向跳转和一一对应机制说明。 |
| [`n8n流程与漏斗对照及「每阶段出表」方案.md`](../shopify最新产品/n8n流程与漏斗对照及「每阶段出表」方案.md) | n8n 版本流程和每阶段产出表的参考方案。 |
| [`定制化邮件写作方案.md`](../shopify最新产品/定制化邮件写作方案.md) | 邮件开发和定制化邮件写作策略说明。 |

## F. 输入模板与来源文件

| 文件 | 用途 |
| --- | --- |
| [`品牌上传信息表格.csv`](../shopify最新产品/品牌上传信息表格.csv) | 品牌上传主模板，通常是整个流程的起点。 |
| [`爬虫目标网站_上传模板.csv`](../shopify最新产品/爬虫目标网站_上传模板.csv) | 抓取目标导入模板。 |
| [`澳新品牌_爬虫输入.csv`](../shopify最新产品/澳新品牌_爬虫输入.csv) | 澳新专用抓取输入文件。 |
| [`companies_for_email.example.csv`](../shopify最新产品/companies_for_email.example.csv) | 邮件侧示例输入文件。 |
| [`定时待抓品牌.csv`](../shopify最新产品/定时待抓品牌.csv) | 定时或排程抓取时使用的待抓品牌池。 |

## G. 筛查与抓取中间结果

| 文件 | 用途 |
| --- | --- |
| [`url_check_results.csv`](../shopify最新产品/url_check_results.csv) | 链接检查结果，常作为后续抓取输入。 |
| [`澳新_快速检测结果.csv`](../shopify最新产品/澳新_快速检测结果.csv) | 澳新专用快速检测结果。 |
| [`澳新_有效店铺.csv`](../shopify最新产品/澳新_有效店铺.csv) | 澳新流程中的有效店铺清单。 |
| [`澳新_有效店铺_全量.csv`](../shopify最新产品/澳新_有效店铺_全量.csv) | 澳新流程的全量有效店铺清单。 |
| [`澳新_仅假睫毛产品.csv`](../shopify最新产品/澳新_仅假睫毛产品.csv) | 经过品类过滤后保留的假睫毛产品集。 |
| [`products_prefiltered_excluded.csv`](../shopify最新产品/products_prefiltered_excluded.csv) | 预筛阶段被排除的产品样本。 |

## H. 主表与 MiniMax 交接文件

| 文件 | 用途 |
| --- | --- |
| [`products_for_minimax.csv`](../shopify最新产品/products_for_minimax.csv) | 主交接表，供 MiniMax 或后续图片处理流程使用。 |
| [`products_for_minimax_from_final_filtered.csv`](../shopify最新产品/products_for_minimax_from_final_filtered.csv) | 从最终筛选结果导出的 MiniMax 输入版本。 |

## I. 子流程辅助文件

| 文件 | 用途 |
| --- | --- |
| [`澳新_筛查汇总.txt`](../shopify最新产品/澳新_筛查汇总.txt) | 澳新流程的人工可读汇总。 |
| [`requirements.txt`](../shopify最新产品/谷歌图片下载minimax生图处理/requirements.txt) | 图片处理和 Drive 上传子流程的依赖列表。 |
| [`品牌库_链接筛查汇总.txt`](../shopify最新产品/谷歌图片下载minimax生图处理/品牌库_链接筛查汇总.txt) | 品牌库链接筛查结果汇总。 |
| [`品牌库_筛选汇总.txt`](../shopify最新产品/谷歌图片下载minimax生图处理/品牌库_筛选汇总.txt) | 品牌库筛选结果汇总。 |
| [`run_upload.sh`](../shopify最新产品/谷歌图片下载minimax生图处理/run_upload.sh) | 上传流程快捷执行脚本。 |
| [`查找产品图册路径.sh`](../shopify最新产品/谷歌图片下载minimax生图处理/查找产品图册路径.sh) | 本地图片路径辅助定位脚本。 |

## J. 归档模块

这部分是历史邮件系统沉淀，不建议作为当前主链路，但保留作参考。

| 文件 | 用途 |
| --- | --- |
| [`unibeauty_v2/README.md`](../shopify最新产品/unibeauty_v2/README.md) | 旧版邮件系统的说明文档。 |
| [`unibeauty_v2/brands.py`](../shopify最新产品/unibeauty_v2/brands.py) | 旧版系统中的品牌数据处理。 |
| [`unibeauty_v2/config.py`](../shopify最新产品/unibeauty_v2/config.py) | 旧版系统配置。 |
| [`unibeauty_v2/content.py`](../shopify最新产品/unibeauty_v2/content.py) | 旧版系统内容生成逻辑。 |
| [`unibeauty_v2/db.py`](../shopify最新产品/unibeauty_v2/db.py) | 旧版系统数据库访问层。 |
| [`unibeauty_v2/generate.py`](../shopify最新产品/unibeauty_v2/generate.py) | 旧版系统生成逻辑入口。 |
| [`unibeauty_v2/review.py`](../shopify最新产品/unibeauty_v2/review.py) | 旧版系统审核逻辑。 |
| [`unibeauty_v2/send.py`](../shopify最新产品/unibeauty_v2/send.py) | 旧版系统发送逻辑。 |

## 阅读建议

给新同事的推荐阅读顺序：

1. [`10分钟看懂Shopify产品抓取链路.md`](./10分钟看懂Shopify产品抓取链路.md)
2. 本页 `README`
3. [`完整工作流说明.md`](../shopify最新产品/完整工作流说明.md)
4. [`WORKFLOW_PHASE0.md`](../shopify最新产品/WORKFLOW_PHASE0.md)
5. [`workflow_run.sh`](../shopify最新产品/workflow_run.sh)
6. [`workflow_phase1.sh`](../shopify最新产品/workflow_phase1.sh)
7. [`workflow_phase3.sh`](../shopify最新产品/workflow_phase3.sh)

## 共享注意事项

这个仓库里存在本地运行相关文件，给外部同事展示时建议优先看本页列出的脚本和文档，不要直接共享以下敏感文件：

- `shopify最新产品/.env`
- `shopify最新产品/谷歌图片下载minimax生图处理/credentials.json`
- `shopify最新产品/谷歌图片下载minimax生图处理/token.json`

如果后续需要，我可以继续把这份目录说明拆成更适合对外展示的版本，例如：

- 按流程画成模块图
- 增加“新同事 10 分钟上手”说明
- 单独补一份 Drive 上传流程 README
