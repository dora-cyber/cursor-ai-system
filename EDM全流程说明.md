# UniBeauty EDM 全流程说明

> **三条清晰路径** → **[邮件系统完整流程.md](./邮件系统完整流程.md)**

## 流程概览

```
目标客户收集（个人+公司邮箱）→ 域名验证+优先选择 → 占位符
         ↓
联系人上传 → MX 验证 → 占位符准备 → 内容生成 → 审阅 → 群发 → 退信停发 + 打开统计
                                    ↑
                    二次定制：思路 + 内容蓄水池 → 完整邮件（可手动编辑后发送）
```

### 快速路径：目标客户收集表（推荐下午群发前使用）

1. 填写 `邮箱验证系统/目标客户收集_标准格式.csv`（个人邮箱 + 公司邮箱，公司优先）
2. 运行 `cd 邮箱验证系统 && python collect_target_customers.py` → 输出到 `输出/目标联系人_占位符.csv`
3. 运行 `python 合并待发.py`（项目根目录）→ 生成 `3_邮件群发/输入/待发邮件.csv`
4. `cd 3_邮件群发 && python import_emails.py` 后审阅、发送

## 小程序式固定文件夹（待处理/）

只需把文件放到 `unibeauty_v2/待处理/` 对应子文件夹，运行 `python run_drop.py`：

| 文件夹   | 用途                 |
|----------|----------------------|
| 思路/    | 放 思路.txt，按思路 + 内容蓄水池 生成邮件 |
| contacts/| 放 联系人.csv（供 EDM 流程）    |
| output/  | 生成的邮件输出目录             |

---

## 邮箱验证系统（独立模块）

**目录**：`邮箱验证系统/` — 包含 **1. 邮箱验证** 和 **2. 目标客户信息收集**

### 1. 邮箱验证

```bash
cd 邮箱验证系统

# 将联系人 CSV/Excel 放入 输入/，运行
python mx_verify.py
```

**输出**（在 `输出/`）：
- `mx_verify_result.xlsx` — 完整验证结果
- `mx_valid_only.xlsx` — 仅有效邮箱

### 2. 目标客户信息收集（推荐）

支持**个人邮箱 + 公司邮箱**双列，公司优先。模板：`目标客户收集_标准格式.csv`

**已联系客户规则**：若该客户之前用过某邮箱，优先沿用不改变。

```bash
cd 邮箱验证系统

# 将客户表放入 输入/ 或使用模板
python collect_target_customers.py

# 若希望沿用历史邮箱（从 DB 或上次输出）
python collect_target_customers.py --history-from-db ../3_邮件群发/outreach.db
# 或 --history 输出/目标联系人_占位符.csv（上次输出的副本）

# 输出到 输出/目标联系人_占位符.csv
```

---

## 2. 生成目标联系人占位符

**方式 A**：目标客户收集（个人+公司双邮箱）→ `python collect_target_customers.py`

**方式 B**：单邮箱格式，从 mx_valid_only 生成：

```bash
cd 邮箱验证系统

python prepare_contacts_for_edm.py --no-verify

# 可选：生成 unibeauty_v2 brands JSON
python prepare_contacts_for_edm.py --no-verify --brands-out 输出/brands_edm.json --route magnetic
```

**输出**（在 `输出/`）：
- `目标联系人_占位符.csv` — 邮箱、联系人、品牌、公司名、国家
- `brands_edm.json`（可选）— 供 unibeauty_v2 使用

---

## 3. 内容写作（unibeauty_v2）

**目录**：`/Users/dora/Downloads/unibeauty_v2/`

```bash
cd /Users/dora/Downloads/unibeauty_v2

# 从 prepare_contacts 输出加载，生成 Day1/4/8 三封信（软磁吸卖点）
python generate.py --from-json /path/to/brands_edm.json

# 或使用 brands.py 中的品牌列表
python generate.py
```

**审阅**：
```bash
python review.py
```

---

## 4. 群发 + 退信停发 + 打开追踪

### 4.1 退信自动停发

- 发送失败（SMTP 报错、地址无效）时，自动将该邮箱标为 `bounced`
- 同一邮箱的后续 Day4、Day8 将不再发送

### 4.2 打开追踪（可选）

1. **部署 tracking_server**（需公网可访问，收件人打开邮件时才能记录）：
   ```bash
   # 本地测试
   python tracking_server.py
   # 报告页: http://localhost:8765/report
   ```

2. **配置 TRACKING_BASE_URL**（公网 URL）：
   ```bash
   export TRACKING_BASE_URL=https://track.yourdomain.com
   ```

3. **发送**：
   ```bash
   export GMAIL_APP_PASSWORD=你的16位密码
   python send.py
   ```

4. **查看打开统计**：
   - 网页：`http://localhost:8765/report`（或你的公网 URL）
   - 导出 CSV：`http://localhost:8765/export_opened`
   - 按打开次数判断跟进频次和方式

---

## 快速命令汇总

| 步骤 | 命令 |
|------|------|
| **固定文件夹一键处理** | `python run_drop.py`（在 待处理/思路/ 放 思路.txt） |
| 按思路生成邮件 | `python custom_generate.py "你的思路"` 或从 思路.txt 读取 |
| MX 验证 | `python mx_verify.py` |
| 占位符 + brands | `python prepare_contacts_for_edm.py mx_valid_only.xlsx --no-verify --brands-out brands_edm.json` |
| 内容生成 | `python generate.py --from-json brands_edm.json` |
| 审阅 | `python review.py` |
| 发送 | `python send.py` |
| 打开统计 | `python tracking_server.py` → 打开 /report |

## API Key 配置

- 在 unibeauty_v2 目录新建 `.env`，写入 `ANTHROPIC_API_KEY=sk-ant-xxx`
- 或复制 `.env.example` 为 `.env` 后填入
- 系统会优先从 .env 加载，无需每次 export
