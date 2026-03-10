# 新品展示 Dashboard：让所有人可见（Google 方案）

- 本地 HTML 只能在你本机打开，**不能**被客户直接访问。
- 要让「所有人」通过一个链接就看到新品展示，需要用 **Google 产品**（或其它托管），推荐用 **Google Sheets** 做 Dashboard。

---

## 方案一：Google Sheets 做 Dashboard（推荐）

**思路**：把「近 N 天新品」数据放到一张 **Google 表格**里，用公式在表格里显示图片，再**分享表格链接**；任何人打开链接就能看到带图的新品表。

### 步骤

1. **生成供 Google Sheets 的 CSV**  
   运行：
   ```bash
   python3 build_new_product_showcase.py products_for_minimax_from_final_filtered.csv 90 showcase_new_products.html
   ```
   会得到：
   - `showcase_new_products.html`（本地预览用）
   - **`showcase_new_products.for_google_sheets.csv`**（用于上传到 Google Sheets）

2. **上传到 Google Sheets**  
   - 打开 [Google Sheets](https://sheets.google.com) → 新建空白表格。  
   - 文件 → 导入 → 上传 → 选择 `showcase_new_products.for_google_sheets.csv`。  
   - 导入位置选「替换电子表格」或「插入新工作表」，完成导入。

3. **在表格里显示图片（Dashboard 效果）**  
   - 假设 CSV 列顺序是：**品牌 | 产品编码 | 图片URL | 产品链接**（A、B、C、D 列）。  
   - 在 **E 列** 第一行写标题「展示图」。  
   - 在 **E2** 写公式：`=IMAGE(C2)`，回车。  
   - 选中 E2，拖动填充柄往下拖到最后一行有数据的行。  
   - 这样每一行都会用 C 列的图片 URL 在表格里显示图片；可适当拉大行高以便看图。

4. **（可选）产品链接可点击**  
   - D 列已是「产品链接」URL；在 Google Sheets 里通常会自动变成可点击链接，点开即到品牌站产品页。

5. **分享给所有人**  
   - 右上角「共享」→「取得链接」→ 将权限设为 **「知道链接的任何人可查看」**。  
   - 复制链接，发给客户或放在邮件/介绍里；**任何人打开这个链接都能看到这张新品 Dashboard**，无需登录。

### 小结

- **Dashboard** = 这张 Google 表格（品牌、产品编码、图片、产品链接）。  
- **所有人可见** = 分享「知道链接的任何人可查看」的表格链接。  
- 之后只要更新 CSV 再重新导入（或在本表格里改数据），所有人刷新就能看到最新新品。

---

## 方案二：Google Sites 做「正式页面」（可选）

如果希望是一个更像「网站页面」的入口，而不是直接打开表格：

- 新建 [Google 站点](https://sites.google.com)。  
- 在页面里插入「嵌入」→ 选择「来自 Google 表格」→ 选上面那张新品 Google 表格。  
- 或只在页面上放一个按钮/链接：「查看新品表」→ 链接到该 Google 表格。  
- 发布站点后，把 **Google Sites 的网址** 分享给客户；他们打开站点即可看到或跳转到新品表。

---

## 方案三：其它托管（非 Google）

若不想用 Google：

- 把本脚本生成的 **HTML 文件** 上传到任意可公网访问的地方（例如 GitHub Pages、Netlify、你自己的服务器），把该 **网页链接** 分享出去，所有人打开链接即可看到展示页。  
- 这样也是「一个链接、所有人可见」的 Dashboard，只是不依赖 Google。

---

## 总结

| 方式           | 是否所有人可见 | 说明 |
|----------------|----------------|------|
| 本地 HTML      | 否             | 仅本机打开，除非自己部署到公网。 |
| **Google Sheets** | 是          | 上传 CSV → 加 =IMAGE(图片URL) → 分享链接；推荐。 |
| Google Sites   | 是             | 站点里嵌入或链接到上面的 Google 表格。 |
| 其它托管 HTML  | 是             | 把生成的 HTML 上传到公网即可。 |

**推荐**：用 **Google Sheets** 做新品展示 Dashboard，用脚本生成的 `*.for_google_sheets.csv` 导入表格，加一列 `=IMAGE(C2)` 显示图片，再分享「知道链接的任何人可查看」的链接，即可实现「一个链接、所有人可见」的展示。
