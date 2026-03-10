# EDM 发送与追踪验证说明

## 一、按日期发送（scheduled_date）

### 逻辑

- `get_pending_emails(conn, today)` 只选取：
  - `status = 'pending'`
  - `scheduled_date <= 今天`（或为 NULL 时也纳入，兼容旧数据）
  - 排除 `bounced` 邮箱
- 每天运行 `python send.py` 时，只发送**今天及之前**应发的邮件。

### 数据来源

| 流程 | scheduled_date 设置位置 |
|------|-------------------------|
| **3_邮件群发**（合并待发 → import） | `import_emails.py`：默认 `scheduled_date = 当天`，导入即当天可发 |
| **unibeauty_v2**（Day1/4/8 序列） | `generate.py`：Day1=当天，Day4=+4天，Day8=+8天 |

### 验证方式

```bash
# 3_邮件群发
cd 3_邮件群发
sqlite3 outreach.db "SELECT id, contact_email, scheduled_date, status FROM emails WHERE status='pending' LIMIT 5;"

# unibeauty_v2
cd unibeauty_v2
sqlite3 outreach.db "SELECT id, contact_email, sequence_day, scheduled_date, status FROM emails WHERE status='pending' ORDER BY scheduled_date LIMIT 10;"
```

---

## 二、打开 + 链接点击追踪

### 1. 打开追踪（像素）

1. **发送时**：若配置了 `TRACKING_BASE_URL`，为每封邮件生成唯一 `tid`，在 HTML 末尾插入 1×1 像素
2. **客户打开邮件时**：客户端请求该图片 URL → `tracking_server` 记录打开次数

### 2. 链接点击追踪（推荐，更可靠）

1. **发送时**：正文中的 `https?://` 链接会自动替换为追踪 URL（如 `.../click/{cid}`），收件人点击时先到你的服务器
2. **客户点击链接时**：请求 `GET /click/{cid}` → 记录点击 → 302 重定向到目标页面
3. **优势**：点击比像素更少被客户端屏蔽，可作为打开追踪的补充

### 3. 查看统计

- 网页：`python3 tracking_server.py` → `http://localhost:8765/report`（含打开+点击两个表）
- 导出：`http://localhost:8765/export_opened`、`http://localhost:8765/export_clicks`
- 命令行：`python3 export_opened.py`（打开）、`python3 export_opened.py --clicks`（链接点击）

### 必要条件

- **TRACKING_BASE_URL** 必须指向**公网可访问**的 tracking_server（收件人打开邮件时需能请求该 URL）
- 本地测试时，收件人打开邮件无法请求 `localhost`，需部署到公网（如 track.yourdomain.com）

### 配置

```bash
# .env 或 export
export TRACKING_BASE_URL=https://track.yourdomain.com
export GMAIL_APP_PASSWORD=你的16位密码
```

### 验证方式

1. 本地启动：`python tracking_server.py`
2. 手动请求：`curl http://localhost:8765/track/某个存在的tid`（需先在 store 中有该 tid）
3. 查看 `./tracking_store.json` 中 `opens` 是否增加
4. 公网部署后，发一封测试邮件，自己打开，检查 report 页是否记录

---

## 三、脚本间数据对齐

| 阶段 | 联系人/公司 | 占位符 | 说明 |
|------|-------------|--------|------|
| **collect_target_customers** | 联系人、品牌、公司名 | - | 公司名=品牌；无联系人时从邮箱前缀提取（如 john.doe → John） |
| **prepare_contacts_for_edm** | 同上 | - | 同上 |
| **合并待发** | 读取 目标联系人_占位符.csv | `{name}` `{company}` | 替换后写入待发邮件.csv |
| **import_emails** | 保存 contact_name, company_name | - | brand=邮箱域名；company 优先从 CSV |
| **send** | 用于追踪 store | - | contact_name/company 写入 tracking_store 供报告用 |

---

## 四、已联系客户：邮箱不改变

**规则**：若某客户之前用过某邮箱联系，后续始终使用该邮箱，不改变。

### 实现方式

`collect_target_customers.py` 和 `prepare_contacts_for_edm.py` 支持 `--history` 和 `--history-from-db`：

```bash
# 方式一：从 outreach.db 自动导出已使用邮箱
cd 邮箱验证系统
python collect_target_customers.py --history-from-db ../3_邮件群发/outreach.db
# 或 unibeauty_v2：--history-from-db /path/to/unibeauty_v2/outreach.db

# 方式二：从上次输出的 目标联系人_占位符.csv 作为历史
python collect_target_customers.py --history ../邮箱验证系统/输出/目标联系人_占位符.csv
```

- **匹配键**：品牌/公司名（忽略大小写）
- **优先级**：历史邮箱 > 公司优先 > 个人
- 历史邮箱必须在本次候选（公司或个人）中，否则走正常选择逻辑

### 导出已使用邮箱（可选）

```bash
# 从 3_邮件群发 DB 导出
sqlite3 3_邮件群发/outreach.db -header -csv "SELECT brand_name AS 品牌, contact_email AS 邮箱 FROM emails WHERE contact_email IS NOT NULL" > 已使用邮箱表.csv
```

---

## 五、Markdown 渲染

- 邮件正文以 **Markdown** 编写（2_写作生成 输出）
- 发送时转为 **HTML**，收件人看到：
  - `**粗体**` → 加粗
  - `### 标题` → 三级标题
  - `- 列表` → 无序列表
  - `1. 列表` → 有序列表
  - `---` → 分隔线

- **3_邮件群发** 和 **unibeauty_v2** 的 `send.py` 均已在 HTML 版本中做 Markdown→HTML 转换
