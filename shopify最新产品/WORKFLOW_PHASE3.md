# Workflow Phase 3：整理与交接（主表 + 产品编码 + MiniMax 输入 + 新品展示）

## 一、Phase 3 做什么

**在 Phase 1（Dashboard）里你筛选、导出 CSV 之后，Phase 3 负责：生成主表、填产品编码、生成给 MiniMax 的输入表、可选生成新品展示。**

- **输入**：你在 Phase 1 面板（`products_advanced_filter.html`）里筛选后导出的 CSV，例如 `products_final_filtered.csv` 或 `products_final_filtered (1).csv`。
- **输出**：
  - **主表**：`products_for_minimax.csv`（含 需要MiniMax处理、产品编码、产品链接、处理后图片URL 等）
  - **给 MiniMax 的输入表**：`for_minimax_input.csv`（只含需要处理的行 + 品牌(slug)、原始产品ID、图片URL、产品编码）
  - **可选**：`showcase_new_products.html` + `showcase_new_products.for_google_sheets.csv`（近 N 天新品展示）

Phase 3 跑完后，你把 `for_minimax_input.csv` 交给 MiniMax 做图片处理；主表留作后续上传、更新「处理后图片URL」、发邮件等用。

---

## 二、Phase 3 内部步骤（脚本顺序）

| 步骤 | 脚本 | 输入 | 输出 |
|------|------|------|------|
| 1 | export_for_minimax.py | 面板导出的 CSV | products_for_minimax.csv（主表雏形，产品编码为空） |
| 2 | assign_product_codes.py | 主表 + 抓取日期(可选) | 主表（产品编码已填） |
| 3 | export_for_minimax_input.py | 主表 | for_minimax_input.csv（给 MiniMax） |
| 4（可选） | build_new_product_showcase.py | 主表 + 天数(如90) | 新品展示 HTML + Google Sheets CSV |

- **抓取日期**：若提供（格式 YYYYMMDD），产品编码会按「暗号」规则生成（品牌-年-月-日+3-批次-序号）；若不提供，则按主表里的「创建时间」推导。
- **品牌缩写**：产品编码里的品牌码来自 `product_code_config.json` 的 `brand_codes`，可自行编辑。

---

## 三、怎么运行

### 一键跑 Phase 3（推荐）

```bash
# 在「更新版shopify查找脚本」目录下
bash workflow_phase3.sh 你在面板里导出的.csv

# 指定抓取日期（用于产品编码批次）
bash workflow_phase3.sh 你在面板里导出的.csv 20260208

# 同时生成近 90 天新品展示
bash workflow_phase3.sh 你在面板里导出的.csv 20260208 --showcase
```

### 手动逐步跑

```bash
python3 export_for_minimax.py "products_final_filtered (1).csv" products_for_minimax.csv
python3 assign_product_codes.py products_for_minimax.csv products_for_minimax.csv 20260208
python3 export_for_minimax_input.py products_for_minimax.csv for_minimax_input.csv
# 可选
python3 build_new_product_showcase.py products_for_minimax.csv 90
```

---

## 四、与 Phase 2（MiniMax）、Phase 4（发邮件）的衔接

- **Phase 2（处理图片）**：把 Phase 3 产出的 `for_minimax_input.csv` 交给 MiniMax；MiniMax 按 图片URL 处理，用 **产品编码** 命名输出。处理完后，由上传脚本/CloudCode 把「处理后图片URL」写回主表。
- **Phase 4（集合发邮件）**：你打算用第三方软件做，主表和新品展示 CSV 可作为数据源；Phase 3 不实现发邮件逻辑。

---

## 五、小结

| 项目 | 说明 |
|------|------|
| **目标** | 把「面板导出的筛选结果」整理成主表 + 产品编码 + MiniMax 输入表 + 可选新品展示。 |
| **输入** | Phase 1 面板导出的 CSV（如 products_final_filtered.csv）。 |
| **输出** | products_for_minimax.csv、for_minimax_input.csv、可选 showcase 文件。 |
| **下一步** | 把 for_minimax_input.csv 交给 MiniMax（Phase 2）；主表留给上传与 Phase 4 用。 |

更细的列说明、产品编码规则、MiniMax 配合方式见 `脚本关系与MiniMax配合说明.md`。
