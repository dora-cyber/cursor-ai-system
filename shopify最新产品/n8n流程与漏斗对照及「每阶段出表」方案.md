# n8n 流程与「品牌漏斗」对照 + 每阶段出表方案

## 一、你的漏斗理解（复述确认）✅

| 阶段 | 名称 | 输入 | 判断内容 | 产出 |
|------|------|------|----------|------|
| **Stage 0** | 输入 | 表格 ~1000 品牌 | brand_name（+ 官网、备注等） | 宽口径品牌列表 |
| **Stage 1** | Shopify 真实性 | Stage 0 | 是否用 Shopify、店铺是否存在、链接是否可访问（非 404/垃圾页） | 「可能是 Shopify 商家」子集 |
| **Stage 2** | 有效网站 | Stage 1 产出 | HTTP 200、非停用/coming soon、非纯 landing | 「确实在运营的 Shopify 网站」 |
| **Stage 3** | 商业真实 | Stage 2 产出 | 有 Product/Collection、文案/SKU/图片、命中品类关键词（lashes/beauty 等） | 「Shopify + 在卖目标产品」 |
| **Stage 4** | 进入系统 | Stage 3 产出 | — | Dashboard、Product code、SKU 分析、价格带、监控 |

一句话：**品牌 → 技术真实 → 商业真实 → 可研究对象** 的漏斗，不是「抓 Shopify」本身。

---

## 决策：全流程用脚本（Python），不再用 n8n 分平台监管 ✅

**结论**：整条漏斗统一用代码（Python）做，每阶段出表；不再在 n8n 和脚本之间分平台监管，避免维护两套。

- **Stage 0**：输入表（品牌名 + 域名/官网）→ 脚本读入即视为 Stage 0。
- **Stage 1**：链接可访问性（+ 可选 Shopify/WooCommerce 探测）→ 出 `stage1_*` 或沿用现有 `phase0_valid_brands.csv` / `品牌库_有效链接.xlsx`。
- **Stage 2**：有效网站（可访问、非 coming soon 等）→ 出 `stage2_valid_site.csv`。
- **Stage 3**：商业真实（有产品/分类、命中品类关键词）→ 出 `stage3_selling_target.csv`，可直接进 Dashboard / 爬虫。
- **Stage 4**：现有 smart_scraper → products_classified → Dashboard / MiniMax / 邮件 等，不变。

实现上采用**方案 B（Python 整条漏斗 + 每阶段出 CSV）**，n8n 本条流程不再作为主路径；若后续需要 n8n 只做触发或报表汇总，再单独接脚本产出表即可。

---

## 二、当前这条 n8n 流程实际在做什么（参考，非主路径）

### 节点与数据流

```
读取历史数据(假睫毛新品清单)
    → 自动判断运行模式(首次全量/增量)
    → 读取品牌列表(Brand_Websites_Domains)
    → 分批处理(batch 3)
    → 循环品牌
    → 筛选启用品牌(启用===true)
    → 获取品牌分类 GET /collections.json
         ├─ 成功 → 检查睫毛分类(改) → 分流_有无睫毛
         └─ 失败 → 记录获取分类失败
```

### 与漏斗的对应关系

| 你的阶段 | 当前 n8n 是否覆盖 | 说明 |
|----------|--------------------|------|
| **Stage 0** | ✅ 有输入 | 「读取品牌列表」读的是 **Brand_Websites_Domains**，列里已有 品牌名称、域名、启用 等，相当于 Stage 0 的表格。 |
| **Stage 1** | ❌ **不在这条流程里** | 没有「判断是否 Shopify、店铺是否存在、链接是否可访问」的节点。流程假设：**域名已经给好**，即 Stage 1 的结果已经事先写进表里（或用别的流程做完）。 |
| **Stage 2** | ⚠️ 部分 | 只有「能否成功请求 `域名/collections.json`」：成功≈能访问 Shopify 的 collections API；失败会进「记录获取分类失败」。没有单独的「200 / 非 coming soon / 非纯 landing」判断。 |
| **Stage 3** | ✅ 有 | 「检查睫毛分类(改)」用关键词（lash, lashes, eyelash, mink, volume…）匹配 collections 标题；「分流_有无睫毛」按 `有睫毛分类` 分流。但代码里 **有睫毛分类 被写死为 true**（超宽松放行），若要用严格过滤需改为 `hasMatch`。 |
| **写表** | ❌ **没有** | 整条流程**只读**了两个 Sheet（历史数据、品牌列表），**没有任何节点把各阶段结果写回表格**。所以目前做不到「从第一步就把所有阶段的表格都给你」。 |

结论：  
- 这条 n8n 是：**在「已有域名 + 启用」的前提下，做「能否拿到 collections + 是否像睫毛类目」**。  
- 它**不包含** Stage 1（Shopify 真实性），也**没有**为 Stage 0/1/2/3 分别输出表格。

---

## 三、「从第一步就给我所有阶段的表格」还缺什么

你要的是：**每个阶段都有一张表**，从第一步开始就把这些表都给我，方便我在你代码跑完的基础上从任意阶段接手。

当前缺口有两块：

1. **Stage 1 不在这条流程里**  
   - 要么在 n8n 里加「Shopify 探测」节点（或子流程），输出「Stage 1 通过」表；  
   - 要么用别的脚本/流程先做出 Stage 1 表，再把这张表当作「读取品牌列表」的输入。

2. **没有「按阶段写表」**  
   - 需要在流程里**显式**为每个阶段增加「写表」动作，例如：  
     - Stage 0：当前品牌列表 → 写 Sheet/CSV「stage0_品牌列表」  
     - Stage 1：Shopify 探测通过 → 写「stage1_Shopify有效」  
     - Stage 2：collections 可访问 / 有效站 → 写「stage2_有效网站」  
     - Stage 3：有睫毛分类 → 写「stage3_在卖目标产品」  

这样你才能「从第一步就开始把所有的表格都给我」。

---

## 四、实现方式（已采纳：全流程 Python）

**采用方案 B**：用 Python 做整条漏斗，每阶段出 CSV，不再依赖 n8n 分平台。

| 阶段 | 脚本/输出 | 说明 |
|------|-----------|------|
| Stage 0 | 输入 CSV/Excel（品牌名 + 域名） | 如 `最终品牌库_360个品牌_全球完整版.xlsx` 或任意宽口径表 |
| **Stage 1** | **`stage1_valid_stores.py`** → **stage1_有效店铺.xlsx** / **stage1_无效或未知.xlsx** | **第一步统一用脚本跑**：识别是否有效子集 + 是否 Shopify / WooCommerce 真实有效页面（不依赖 n8n）。输出含「平台」列。 |
| Stage 2 | （可并入 Stage 1 或单独脚本）→ `stage2_valid_site.csv` | 有效网站：200、非 coming soon 等 |
| Stage 3 | （可并入 phase0 或单独）→ `stage3_selling_target.csv` | 有产品/分类 + 品类关键词 |
| Stage 4 | `smart_scraper_v6_*` 读 **stage1_有效店铺**（或导出 CSV）→ `products_classified.csv` → Dashboard / MiniMax | 现有流程不变 |

**第一步用法**（不再用 n8n）：
```bash
python3 stage1_valid_stores.py 最终品牌库_360个品牌_全球完整版.xlsx
# 或指定输出
python3 stage1_valid_stores.py 品牌表.csv -o stage1_有效店铺.xlsx --failed stage1_无效或未知.xlsx
```
后续若需要「一条命令跑全漏斗」，可写一个总控脚本依次调用各阶段并产出 stage0/1/2/3 的 CSV。

---

## 五、小结

- 漏斗理解（Stage 0→1→2→3→4）和「每阶段一张表」需求不变。  
- **决策**：**全流程用脚本（Python）**，不再用 n8n 分平台监管；每阶段由脚本出表（CSV/Excel）。  
- 当前 n8n 流程仅作参考/备用，主路径为 Python 漏斗 + 每阶段出表。
