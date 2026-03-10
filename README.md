# UniBeauty EDM 邮件系统 — 脚本说明

> 每个脚本的工作任务、解决的问题、用法。供上传 Git 仓库时参考。

---

## 一、项目概览

本系统实现 B2B 冷邮件全流程：**联系人准备 → 内容生成 → 合并待发 → 审阅发送 → 追踪统计**。

| 阶段 | 目录/脚本 | 产出 |
|------|-----------|------|
| 1. 联系人准备 | 邮箱验证系统 | 目标联系人_占位符.csv |
| 2. 内容生成 | 2_写作生成 / unibeauty_v2 | 邮件_*.md 或 db |
| 3. 合并 | 合并待发.py | 待发邮件.csv |
| 4. 发送 | 3_邮件群发 | 已发出、追踪数据 |

---

## 二、根目录脚本

| 脚本 | 工作任务 | 解决的问题 | 用法 |
|------|----------|------------|------|
| **生成序列.py** | 按 二选一配置 调用 cursor 或 unibeauty 的序列生成 | 切换内容源无需改代码 | `python 生成序列.py [--route magnetic] [--market AU]` |
| **写单封.py** | 按 二选一配置 调用 cursor 或 unibeauty 的单封生成 | 同上 | `python 写单封.py "你的思路"` |
| **合并待发.py** | 把联系人 CSV + 邮件 .md 合并为待发邮件.csv | 手动拼接联系人×邮件的繁琐 | `python 合并待发.py` 或 `--mails "邮件_Day1.md,邮件_Day4.md,邮件_Day8.md" --day-offsets 0,4,8` |
| **自检.py** | 检查依赖（pandas/openpyxl/dns/anthropic）和 content 可导入性 | 部署前发现缺包、配置错误 | `python 自检.py` |
| **lusha_enrich_emails.py** | 用 Lusha API 补齐客户表中的缺失邮箱 | 客户表缺邮箱、需批量补全 | 需 Lusha API 配置，见脚本内说明 |

---

## 三、2_写作生成

| 脚本 | 工作任务 | 解决的问题 | 用法 |
|------|----------|------------|------|
| **content.py** | 存储 SYSTEM_PROMPT、ROUTING、ANGLES（写作规则与角度库） | 集中维护所有邮件 prompt 和卖点 | 编辑对应角度描述，无需改脚本 |
| **config.py** | 从 .env 加载 ANTHROPIC_API_KEY、MODEL | API 配置集中管理 | 配合 .env 使用 |
| **generate_sequence.py** | 按某路由前 3 个角度生成 Day1/4/8 三封 .md | 批量生成序列模板 | `python generate_sequence.py [--route magnetic] [--market AU]` |
| **custom_generate.py** | 按思路 + content 角度生成单封邮件 | 把零散思路变成完整邮件 | `python custom_generate.py "思路" [--route xx] [--angle xx]` |

---

## 四、邮箱验证系统

| 脚本 | 工作任务 | 解决的问题 | 用法 |
|------|----------|------------|------|
| **collect_target_customers.py** | 读双邮箱表（个人+公司），MX 验证，选最优邮箱，输出占位符 CSV | 客户表有多个邮箱时自动选公司优先 | `cd 邮箱验证系统 && python collect_target_customers.py` |
| **mx_verify.py** | 验证域名 MX 记录，过滤无效/个人/临时邮箱 | 只发到可送达、业务相关地址 | `cd 邮箱验证系统 && python mx_verify.py` |
| **prepare_contacts_for_edm.py** | 从 mx_valid_only.xlsx 或单列邮箱 CSV 生成目标联系人_占位符.csv | 只有单列邮箱时也能走 EDM 流程 | `cd 邮箱验证系统 && python prepare_contacts_for_edm.py [--no-verify] [--brands-out 输出/brands_edm.json]` |

---

## 五、3_邮件群发

| 脚本 | 工作任务 | 解决的问题 | 用法 |
|------|----------|------------|------|
| **import_emails.py** | 把 待发邮件.csv 导入 SQLite 草稿表 | CSV 转为可审阅、可发送的记录 | `cd 3_邮件群发 && python import_emails.py` |
| **review.py** | 交互式审阅草稿：Y 放行 / E 编辑 / S 跳过 | 发前逐封确认或修改 | `python review.py` |
| **send.py** | 通过 Gmail SMTP/API 或配置的 SMTP 发信 | 批量发 EDM，带限速、追踪 | `python send.py` 或 `--dry-run` / `--check` |
| **tracking_server.py** | Flask 服务，记录打开/点击，提供 1x1 追踪图 | 统计谁打开、谁点了链接 | `python tracking_server.py` → 需部署到公网 URL |
| **export_sent_status.py** | 导出已发清单：每邮箱 Day1/4/8 等列，1=已发 0=未发 | 一眼看出序列进度 | `python export_sent_status.py [-o 已发送清单.csv]` |
| **db.py** | SQLite 表结构及操作（emails、send_log） | 草稿与发送记录持久化 | 被 import_emails、review、send 调用 |
| **config.py** | 加载 Gmail、DB 路径、追踪 URL 等 | 发信与追踪配置集中管理 | 配合 .env 使用 |

---

## 六、unibeauty_v2（按品牌定制）

| 脚本 | 工作任务 | 解决的问题 | 用法 |
|------|----------|------------|------|
| **content.py** | 角度库（当前为从 cursor 加载的适配层） | 按品牌选不同角度的内容源 | 编辑 cursor 的 content 或恢复独立版本 |
| **generate.py** | 按 brands 数据为每个品牌生成 Day1/4/8，写入 db | 每品牌不同角度、不同内容 | `python generate.py [--from-json brands_edm.json] [--brand 名称] [--force]` |
| **custom_generate.py** | 思路 + content 生成单封邮件 | 与 cursor 的 custom_generate 同类 | `python custom_generate.py "思路"` |
| **run_drop.py** | 扫描 待处理/思路/*.txt，批量生成到 output/ | 放文件即生成，小程序式 | `python run_drop.py` |
| **export_to_csv.py** | 把 unibeauty db 草稿导出为 cursor 3_邮件群发 可用的 CSV | 打通 unibeauty → cursor 发送流程 | `python export_to_csv.py --to-cursor` |
| **config.py** | 加载 API、Gmail、DB 等配置 | 配置集中管理 | 配合 .env |
| **db.py** | unibeauty 的 SQLite 操作 | 存储按品牌生成的邮件 | 被 generate、export 调用 |
| **brands.py** | 品牌列表（brand_name, country, route, contacts, note） | 按品牌定制的数据源 | 被 generate 读取，可改为 --from-json |

---

## 七、配置与环境

| 文件 | 用途 |
|------|------|
| `.env` | ANTHROPIC_API_KEY、GMAIL_APP_PASSWORD、TRACKING_BASE_URL 等（不提交） |
| `二选一配置.json` | 序列生成 / 单封写思路 选 cursor 或 unibeauty |

---

## 八、典型流程

```bash
# 路径 A：模板序列（日常）
cd 邮箱验证系统 && python collect_target_customers.py
cd .. && python 生成序列.py
python 合并待发.py --mails "邮件_Day1.md,邮件_Day4.md,邮件_Day8.md" --day-offsets 0,4,8
cd 3_邮件群发 && python import_emails.py && python review.py && python send.py

# 路径 B：按品牌定制
cd unibeauty_v2 && python generate.py --from-json ../邮箱验证系统/输出/brands_edm.json
python export_to_csv.py --to-cursor
cd ../3_邮件群发 && python import_emails.py && python review.py && python send.py

# 路径 C：单封
python 写单封.py "我想强调软磁吸专利"
python 合并待发.py
cd 3_邮件群发 && python import_emails.py && python review.py && python send.py
```
