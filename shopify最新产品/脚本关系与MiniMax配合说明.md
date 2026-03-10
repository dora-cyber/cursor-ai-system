# 脚本关系与 MiniMax 配合说明

## 一、脚本之间的关系（流程图）

```
【你的参考文档】
  products_final_filtered (1).csv   （Downloads，唯一数据源）
           │
           ▼
┌──────────────────────────────────┐
│  1. export_for_minimax.py        │  生成主表：品牌、原始产品ID、图片URL、创建时间、
│     输入：参考文档 CSV             │  需要MiniMax处理、产品链接、产品编码(空)、处理后图片URL(空)
│     输出：products_for_minimax_   │
│           from_final_filtered.csv │
└──────────────────────────────────┘
           │
           ▼
┌──────────────────────────────────┐
│  2. assign_product_codes.py      │  为每一行生成「产品编码」（如 AL-2026-02-001），
│     输入：上一步的主表 CSV         │  便于后续上传、表格更新、客户要图时查找
│     输出：同一主表（产品编码列已填）│
└──────────────────────────────────┘
           │
           ├─────────────────────────────────────────────┐
           │                                             │
           ▼                                             ▼
┌──────────────────────────────────┐         ┌──────────────────────────────────┐
│  2b. export_for_minimax_input.py  │         │  4. build_new_product_showcase.py │
│     输入：主表 CSV                 │         │     输入：主表 CSV + 天数(如90)   │
│     输出：for_minimax_input.csv   │         │     输出：showcase_new_products   │
│     （只保留需要处理的行+必要列）   │         │           .html（本地预览）        │
└──────────────────────────────────┘         │           .for_google_sheets.csv  │
           │                                 │           （所有人可见的 Dashboard）│
           ▼                                 └──────────────────────────────────┘
┌──────────────────────────────────┐
│  3. MiniMax（你那边操作）          │
│     只做：按图片URL处理图片        │
│     输入：for_minimax_input.csv   │
│     输出：处理后的图片（按产品编码 │
│           命名的文件或 URL）       │
└──────────────────────────────────┘
           │
           ▼
┌──────────────────────────────────┐
│  5. 上传脚本 / CloudCode（后续）  │  按品牌上传到 Google Drive，
│     输入：主表 + MiniMax 输出的   │  把每个文件的分享链接写回主表「处理后图片URL」
│           图片（路径或 URL）      │
│     输出：主表更新（处理后图片URL │
│           已填）、Drive 文件夹    │
└──────────────────────────────────┘
```

- **1 → 2**：主表先生成，再填产品编码；主表是后续所有步骤的「中心表」。
- **2 → 2b**：用主表生成给 MiniMax 的精简表（只含需要处理的行 + 必要列）。
- **2b → 3**：把 `for_minimax_input.csv` 发给 MiniMax；MiniMax 按 图片URL 处理，用 产品编码 命名输出。
- **2 → 4**：主表也可以直接用来生成「近 N 天新品」展示（HTML + Google Sheets CSV），与 MiniMax 是否做完无关；有「处理后图片URL」后展示页会自动优先用处理后的图。
- **3 → 5**：MiniMax 只负责出图；上传到 Drive、写回「处理后图片URL」由我们这边的脚本/CloudCode 完成。

---

## 二、各脚本的输入输出（速查）

| 脚本 | 输入 | 输出 |
|------|------|------|
| **export_for_minimax.py** | 参考文档：`products_final_filtered (1).csv` | `products_for_minimax_from_final_filtered.csv`（主表，产品编码/处理后图片URL 为空） |
| **assign_product_codes.py** | 上一步的主表 CSV | 同一文件，产品编码列已填（如 AL-2026-02-001） |
| **export_for_minimax_input.py** | 主表 CSV | `for_minimax_input.csv`（只含需要处理的行 + 品牌(slug)、原始产品ID、图片URL、产品编码、创建时间） |
| **build_new_product_showcase.py** | 主表 CSV、天数（如 90） | `showcase_new_products.html`、`showcase_new_products.for_google_sheets.csv` |
| **MiniMax** | `for_minimax_input.csv`（由上一步生成） | 处理后的图片（按产品编码命名的文件或 URL） |
| **上传脚本 / CloudCode** | 主表 + MiniMax 输出的图片 | 主表更新（处理后图片URL）、Drive 按品牌存放 |

---

## 三、产品编码：V1/V2 按时间线自动判断

- **V1/V2/V3** = 第几次抓取，按**时间线**自动判断：12/1、2/8、2/14 → V1、V2、V3。
- 传入抓取日期（YYYYMMDD），脚本按**时间顺序**自动分配 V；无需明确写几月几号，主图生成后再确认抓取时间即可。
- 品牌缩写：来自 **product_code_config.json** 的 brand_codes，可自行编辑（如 Amor→AM，不用 AL）。
- 每个图片**唯一编码**：格式 `{品牌}-V{n}-{序号}`，如 AM-V1-001。
- 命令示例：  
  `python3 assign_product_codes.py products_for_minimax_from_final_filtered.csv products_for_minimax_from_final_filtered.csv 20260208`  
  编码格式：`AM-V2-001`（品牌-V2-序号；20260208 按时间线为第 2 次抓取）。

---

## 四、你应该如何让 MiniMax 配合这些脚本工作

### 1. MiniMax 只做一件事

- **只做**：根据你给的「图片 URL」下载图片 → 按你的要求处理（去字、去包装、只留产品等）→ 输出处理后的图片。
- **不做**：产品编码、上传 Google Drive、更新表格、做展示页；这些都由上面的脚本/CloudCode 完成。

### 2. 你给 MiniMax 的表格与列

建议给 MiniMax 的是一张「精简表」，只包含**需要处理的那些行**，且列尽量少，方便 MiniMax 使用：

- **必须有的列**：  
  **品牌(slug)**、**原始产品ID**、**图片URL**、**产品编码**
- **可选列**：创建时间（若 MiniMax 要按时间命名或分类可保留）。

这样做的原因：

- **图片URL**：MiniMax 用这个去下载并处理图片。
- **产品编码**：我们这边已经用 `assign_product_codes.py` 生成好了（如 AL-2026-02-001）；让 MiniMax 用这个作为**输出文件名**（如 `AL-2026-02-001.png`），这样和主表一一对应，后面上传脚本才能正确把「处理后图片URL」写回主表。
- **原始产品ID**：方便你或 MiniMax 对账、排查问题。

操作上可以：

1. 运行 **export_for_minimax_input.py**，从主表自动生成 `for_minimax_input.csv`（已筛 需要MiniMax处理=是，只保留 品牌(slug)、原始产品ID、图片URL、产品编码、创建时间）：
   ```bash
   python3 export_for_minimax_input.py products_for_minimax_from_final_filtered.csv for_minimax_input.csv
   ```
2. 把生成的 **for_minimax_input.csv** 发给 MiniMax 即可。

### 3. 你要求 MiniMax 返回什么

- **必须**：  
  每张图对应一个文件，**文件名 = 该行的产品编码**（如 `AL-2026-02-001.png`）。  
  这样我们这边的上传脚本才能按「产品编码」把处理后的图与主表对应起来，并填「处理后图片URL」。
- **可选**：  
  - 若 MiniMax 能直接给出「处理后的图片 URL」，可以再给一份「产品编码 → 处理后图片URL」的列表或 CSV，我们这边可以据此直接更新主表的「处理后图片URL」，无需先下载再上传。  
  - 若 MiniMax 只给本地文件：那就把「按产品编码命名的图片文件夹」交给上传脚本/CloudCode，由它上传到 Drive 并写回主表。

### 4. 建议给 MiniMax 的说明（可直接复制）

你可以把下面这段发给 MiniMax，让他们按这个规则配合上面的脚本：

```
【任务】
请根据我提供的表格处理产品图片：表格中每一行有一张图（列「图片URL」），请下载该图并按我们的要求做处理（去文字/包装/只保留产品等）。

【命名规则】
处理后的图片文件名必须使用表格中的「产品编码」列，例如：
- 产品编码 = AL-2026-02-001  → 输出文件命名为 AL-2026-02-001.png
这样我们才能把每张处理后的图与表格中的行一一对应。

【你需要的列】
我会提供至少：品牌(slug)、原始产品ID、图片URL、产品编码。
你只需根据「图片URL」下载并处理，用「产品编码」作为输出文件名即可。

【输出】
请返回：按产品编码命名的处理后图片（如 AL-2026-02-001.png）。
若你能提供每张图的可访问 URL，请一并提供「产品编码 → URL」的列表或 CSV，方便我们直接更新表格。
```

---

## 五、你这边建议的操作顺序（和 MiniMax 的配合点）

1. **生成主表并填好产品编码**（在脚本目录下执行）  
   ```bash
   python3 export_for_minimax.py "/Users/dora/Downloads/products_final_filtered (1).csv" products_for_minimax_from_final_filtered.csv
   # 用抓取日期（如 20260208）时，编码格式为 AM-V1/V2-001，V 按时间线自动判断
   python3 assign_product_codes.py products_for_minimax_from_final_filtered.csv products_for_minimax_from_final_filtered.csv 20260208
   # 或省略抓取日期，用创建年月：AM-2026-02-001
   python3 assign_product_codes.py products_for_minimax_from_final_filtered.csv products_for_minimax_from_final_filtered.csv
   ```
2. **生成给 MiniMax 的输入表**  
   ```bash
   python3 export_for_minimax_input.py products_for_minimax_from_final_filtered.csv for_minimax_input.csv
   ```  
   把 **for_minimax_input.csv** 发给 MiniMax。
3. **把下面的「建议给 MiniMax 的说明」一并发给 MiniMax**，让他们按「产品编码」命名输出文件。
4. **MiniMax 处理完后**  
   - 若他们给的是**本地文件夹**：把该文件夹路径（以及主表路径）交给上传脚本/CloudCode，由它按品牌上传到 Drive，并把分享链接写回主表的「处理后图片URL」。  
   - 若他们给的是**产品编码 → URL** 的列表/CSV：可以用我们这边的脚本（或你手动）根据产品编码把主表里的「处理后图片URL」列更新掉。
5. **做「所有人可见」的新品展示**  
   ```bash
   python3 build_new_product_showcase.py products_for_minimax_from_final_filtered.csv 90 showcase_new_products.html
   ```  
   用生成的 `showcase_new_products.for_google_sheets.csv` 按「新品展示_Dashboard_Google方案.md」上传到 Google Sheets，分享链接即可。

---

## 六、相关文档（放在一起看）

| 文档 | 内容 |
|------|------|
| **新旧图片一一对应实现说明.md** | **新旧图一一对应怎么实现**：靠「产品编码」；我们生成、交给 MiniMax 用、再按它把新图 URL 写回表格；MiniMax 必须用产品编码命名输出或返回 产品编码→URL |
| **双向跳转与一一对应说明.md** | 表格里只存 URL、产品编码 ↔ 处理后图片URL ↔ 表格行 ↔ 产品链接 |
| **MiniMax之后全流程说明.md** | MiniMax 只做处理；产品编码、上传、更新表、展示页由我们做 |
| **新品展示_Dashboard_Google方案.md** | 用 Google Sheets 做「所有人可见」的新品展示、操作步骤 |

---

## 七、一句话总结

- **脚本关系**：参考文档 → 主表(export) → 填产品编码(assign) → 主表既给 MiniMax 用，也给展示页用；MiniMax 只出图，上传与填表由我们脚本/CloudCode 做。
- **MiniMax 配合方式**：你给「精简表」（含 图片URL + 产品编码），要求 MiniMax 用**产品编码**命名输出文件（或再给 产品编码→URL）；我们这边用主表 + MiniMax 输出做上传和展示。
