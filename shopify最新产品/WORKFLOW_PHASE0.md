# Workflow Phase 0：链接真实有效性 + 假睫毛品类筛查（筛出有效品牌）

## 一、Phase 0 做什么

**两件事：① 筛出「链接真实、有效、且确认为 Shopify 店铺」；② 再筛一层「是否做假睫毛」。**

- **输入**：你提供的一张表（CSV 或 Excel），里面有大约几百到上千个品牌；表中至少要有「品牌名」和「域名/官网/链接」信息（列名可灵活，见下文）。
- **步骤**：先请求 `products.json` 确认 Shopify；再请求 `collections.json`，若分类标题/handle 命中假睫毛关键词（lash、lashes、假睫毛、mink 等）则保留，否则记为「非假睫毛品类」不进入有效表。
- **输出**：一张「有效且做假睫毛」的品牌表（`phase0_valid_brands.csv`），可直接作为 **Phase 1（Dashboard）** 的输入。

整体流程编号约定：

- **Phase 0**：前期筛选（本阶段）→ 筛出有效品牌  
- **Phase 1**：Dashboard（产品抓取 + 数据增强 + 筛选面板）  
- **Phase 2**：处理图片（如 MiniMax）  
- **Phase 3**：集合发邮件  

Phase 0 全部用 **Python** 完成，不依赖 n8n。

---

## 二、你怎么把「有效」筛出来（筛查逻辑说明）

### 1. 输入表里需要有什么

- 必须能识别出两类信息：**品牌名**、**域名或链接**。  
- 支持的列名（不区分中英文表头，脚本会按下面顺序找）  
  - **品牌名**：`品牌名`、`品牌名称`、`brand_name`、`brand`、`名称`、`name`  
  - **域名/链接**：`域名`、`官网`、`url`、`link`、`网站`、`domain`、`website`  
- 域名可以写成：  
  - 纯域名：`example.com`、`www.example.com`  
  - 带协议：`https://www.example.com`、`https://example.com/shop`  
  脚本会自动去掉协议和路径，只保留主机名（如 `example.com`）。

### 2. 对每一行做了什么（筛查步骤）

对表格里的每一行：

1. **解析品牌名和域名**  
   用上面支持的列名，从当前行里取出「品牌名」和「域名/链接」；若取不到域名，则该行记为「未通过」，原因写「无有效域名」。

2. **链接真实有效性 + 是否 Shopify**  
   请求 `https://{解析出的域名}/products.json`。  
   - **若**：HTTP 200 且返回合法 JSON 且含 `"products"` 键（且为数组）→ 进入下一步。  
   - **否则**：记录失败原因，写入「未通过」表。

3. **信息有效性：是否做假睫毛**  
   请求 `https://{解析出的域名}/collections.json`，检查分类标题和 handle 是否命中假睫毛关键词（lash、lashes、eyelash、假睫毛、mink、strip lash、cluster lash 等）。  
   - **若**：任一分类命中 → 写入有效表。  
   - **否则**：记为「非假睫毛品类」，写入「未通过」表。  
   - 若希望只筛 Shopify、不筛品类，可加参数 `--skip-lash-check` 跳过本步。

### 3. 输出表含义

- **有效品牌表**（默认 `phase0_valid_brands.csv`）  
  - 列：`品牌名`、`域名`、`url`、`status_code`、`is_accessible`、`可抓取`、`error`。  
  - 每一行 = 通过「Shopify 有效 + 做假睫毛」筛查的品牌，可直接作为 Phase 1 的输入。  
- **未通过表**（默认 `phase0_failed.csv`）  
  - 原始列保留，并增加「筛查结果」「error」等，方便你排查为什么某条没通过。  
- **汇总**（默认 `phase0_summary.txt`）  
  - 总行数、通过数、未通过数、输出文件名，便于你一眼看清结果。

---

## 三、怎么运行（命令行）

### 1. 用 Python 直接跑

```bash
# 在「更新版shopify查找脚本」目录下
python3 phase0_valid_brands.py 你的品牌表.csv
```

- 支持格式：`.csv`、`.xlsx`、`.xls`。  
- 可选参数示例：  
  - `-o phase0_valid_brands.csv`：指定有效品牌输出文件名。  
  - `--output-failed phase0_failed.csv`：指定未通过表文件名。  
  - `--output-summary phase0_summary.txt`：指定汇总文件名。  
  - `--timeout 12`：单次请求超时秒数（默认 12）。  
  - `--max-rows 20`：只处理前 20 行（方便快速试跑）。  
  - `--skip-lash-check`：跳过「是否做假睫毛」筛查，只保留 Shopify 有效站。

### 2. 用一键脚本跑（推荐）

```bash
bash workflow_phase0.sh 你的品牌表.csv
```

若希望 Phase 1 直接使用默认的 `url_check_results.csv`，可以：

```bash
bash workflow_phase0.sh 你的品牌表.csv -o url_check_results.csv
```

这样 Phase 0 产出的有效表会直接叫 `url_check_results.csv`，Phase 1 不用改参数。

---

## 四、和 Phase 1 的衔接

- Phase 0 的**有效品牌表**（如 `phase0_valid_brands.csv`）列格式与 `url_check_results.csv` 一致。  
- Phase 1 的用法（见 `workflow_phase1.sh`）：  
  ```bash
  bash workflow_phase1.sh phase0_valid_brands.csv
  ```  
  或先把有效表复制为默认名再跑 Phase 1：  
  ```bash
  cp phase0_valid_brands.csv url_check_results.csv
  bash workflow_phase1.sh
  ```

---

## 五、依赖

- Python 3  
- `pandas`、`requests`  
- 若输入为 Excel，需要 `openpyxl`（`pip install openpyxl`）

---

## 六、小结

| 项目       | 说明 |
|------------|------|
| **目标**   | 从你给的品牌表里，筛出「链接真实、有效、且是 Shopify 店铺」的品牌。 |
| **输入**   | 你上传的表格（CSV/Excel），含品牌名 + 域名/官网/链接。 |
| **筛查方式** | 对每个域名请求 `https://{域名}/products.json`，200 + 合法 JSON + 含 `products` → 有效。 |
| **输出**   | `phase0_valid_brands.csv`（有效品牌）、`phase0_failed.csv`（未通过）、`phase0_summary.txt`（汇总）。 |
| **下一步** | 把有效品牌表作为 Phase 1 输入，做 Dashboard 与后续流程。 |

Phase 0 只负责「有效品牌」的筛查；品类、产品、图片等都在 Phase 1 及之后处理。
