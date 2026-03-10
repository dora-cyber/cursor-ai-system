# 假睫毛业务 — 序列发信脚本

用 **Google Workspace 企业邮箱** 或 **SMTP 多账号**（企业邮箱 + Gmail + QQ 等）按序列时间发信：**发件名单不固定**，你会有多类客户名单 CSV（如本批 130 品牌、欧洲 40 品牌、新品推广名单等），**每次发信前先选择当次要用的名单文件，再启动 run_sequence**；脚本按 30 小时间隔与今日上限发信，**发前用 Gmail API 检测是否已回复，已回复则自动剔除队列**。状态精确到分钟，记录在当次指定的 tracker CSV。

- **邮件正文模板**：**唯一来源**为 **`睫毛邮件/v2/`** 下的 `*_v2.md`，按编号顺序作为序列第 1、2、3… 封；无需自建 email_template.txt。
- **6 账号、每天 600 封**：脚本 **run_sequence.py** 已支持多账号轮发（每账号 100 封/天）。配置方式与「哪个文件填什么」见下方 **配置与执行一览** 和 **配置清单_6账号发信.md**。

---

## 固定邮件模板规范（睫毛邮件/v2 为准）

**模板唯一来源**：`睫毛邮件/v2/` 下的 `*_v2.md`，按编号（02、03…34）作为序列第 1、2…33 封。脚本自动加 Dear 称呼；v2 模板已含公司介绍、官网、落款、退订。

| 序号 | 要求 | 说明 |
|------|------|------|
| **1** | **称呼** | 脚本自动加 **Dear {{company_name}} {{contact_name}},**（v2 模板无需写）。 |
| **2** | **公司介绍 + 官网** | v2 模板已含；落款含 Website。 |
| **3** | **退订** | v2 模板已含 Unsubscribe 链接。 |

- **修改模板**：直接编辑 `睫毛邮件/v2/` 下对应 `.md` 即可；首行 `**Subject:** xxx`。
- **排版**：支持 Markdown，发送时转 HTML。

---

## 与《UniBeauty EDM 自动化执行框架》的关系

本脚本是框架中的 **本地简化版**：不依赖 Google Sheets、Gemini、OpenClaw，用本地 CSV + 本地模板即可跑序列发信。

| 框架能力 | 本脚本（邮件序列发送） | 完整版（见框架文档） |
|----------|------------------------|------------------------|
| 数据源 | 本地 CSV 名单（**每次运行前选择当次名单文件**，不固定为 leads.csv） | Google Sheets「发信名单」 |
| 状态记录 | 本地 `status_tracker.csv` | Sheet 内「上次发送时间 / 序列阶段 / 状态」 |
| 模板 | `睫毛邮件/v2/*_v2.md`（唯一来源） | `template_1.txt`～`template_43.txt`，多套推荐模板 |
| 开场白 | 模板内固定或手写 | Gemini 为 A 级/VIP 生成个性化开场白并缓存 |
| 发信与回复检测 | Gmail API，30h 间隔，回复即标 Replied 退出 | 同左，多账号轮询、每账号每日≤100 封 |
| 调度 | 手动运行 `python run_sequence.py` | OpenClaw 每日 09:00 触发 `/run`，定时监控与告警 |

完整流程（邮箱验证 → 写入 Sheet → Gemini 预生成 → engine + FastAPI → OpenClaw 调度）见：**逻辑框架——全流程自动化/UniBeauty_EDM自动化执行框架.docx**；本目录旁的 **edm_engine** 为完整版引擎与 API 实现。  
**完整版 step-by-step 部署**（edm_engine 结构、prepare_contacts、config、engine、api、测试清单）见：**逻辑框架——全流程自动化/UniBeauty_Cursor部署文档.md**。

---

## 配置与执行一览（你要填什么、怎么跑）

下面这一块是「**我能不能看懂、按文档执行**」的速查。脚本（run_sequence.py）已写好 6 账号轮发、每天 600 封（每账号 100），你只需要把账号信息填对、跑一条命令。

### 你要填写的文件（都在「邮件序列发送」目录下）

| 文件 | 填什么 | 必填？ |
|------|--------|--------|
| **smtp_accounts.json** | 所有用 SMTP 的账号：企业邮箱（若用 SMTP）、Jamail、4 个 QQ 等。每账号写 host、port、user、password、from。格式见 **smtp_accounts.example.json**。 | 用 SMTP 时必填；仅用 Gmail API 可不建 |
| **.env** | 统一收件邮箱、每日总量、多账号列表等。复制 **config.example.env** 为 **.env** 后改。**不要**在 .env 里写 SMTP 密码（密码只写在 smtp_accounts.json）。 | 建议建；不建则用脚本默认值 |
| **credentials.json**（或 credentials.02.json） | 仅当用 **Gmail API** 时：从 Google Cloud 下载的 OAuth 客户端 JSON，放在本目录。 | 用 Gmail 发信时必放 |
| **token.json** | 不用你填。首次用 Gmail 发信时运行脚本会打开浏览器授权，授权后**自动生成**在本目录。 | 用 Gmail 时首次运行后自动有 |
| **发件名单 CSV** | 收件人名单：邮箱、客户名、公司名（列名可为 联系人/公司 或 email/name/company）。**不固定文件名**：每次发信前准备本批名单（如 `leads_130品牌.csv`、`欧洲40品牌.csv`），运行脚本时在提示处输入当次文件名即可。 | 每次发信前必选一份 |

**凭证不要发到对话里**：密码、授权码、API 密钥只保存在你本机的 **smtp_accounts.json** 和 **.env** 里，不要贴到 Cursor 或提交到 git。详见 **配置清单_6账号发信.md**。

### 6 账号、每天 600 封（每账号 100）怎么跑

1. 在 **smtp_accounts.json** 里配好 5 个 SMTP 账号（企业邮箱若用 SMTP、Jamail、qq1～qq4）；若企业邮箱用 Gmail，则只配 Jamail + qq1～qq4，并放好 **credentials.json**、首次运行生成 **token.json**。
2. 在 **.env** 里设（或命令行里写）：
   - `SENDER_ACCOUNTS=gmail,enterprise,jamail,qq1,qq2,qq3,qq4`（企业邮箱用 Gmail API 就写 **gmail**，用 SMTP 就写你在 smtp_accounts 里起的名字如 **enterprise**）
   - `MAX_EMAILS_PER_ACCOUNT=100`
   - `MAX_EMAILS_PER_DAY=600`
3. **每次发信前**：把本批要发的名单 CSV 放到本目录（或确认已在），记下文件名（如 `leads_130品牌.csv`）。
4. 在本目录执行：
   ```bash
   cd 邮件序列发送
   python run_sequence.py
   ```
   按提示**输入当次的名单文件名**（及状态跟踪表文件名），回车后开始发信。脚本会**自动轮换** 6 个账号，每个当天最多 100 封，当天总共最多 600 封。

**更细的步骤**（QQ 授权码怎么拿、Gmail 怎么授权、凭证怎么保管）：见 **配置清单_6账号发信.md**。  
**每次发谁、间隔多少、用哪套模板**：见 **发送安排说明.md**。  
**发件名单相关脚本一览**（每个脚本做什么、输入输出）：见 **邮件发送列表清单.md**。  
**完整执行 Workflow**（每步自动触发、何处需确认、泰语示例）：见 **Workflow_完整执行流程.md**。  
**客户名单与发送规范**（统一格式、审计要点、按当地国语言发送）：见 **客户名单与发送规范.md**。

---

## 一、前置条件

- Python 3.8+
- 已有**发件名单 CSV**：至少包含「邮箱」列，以及「客户名」「公司名」（或 联系人/公司）用于称呼。每次发信时在运行脚本后按提示输入当次的名单文件名（不固定为 leads.csv）。
- 已有 **邮件模板**：`睫毛邮件/v2/` 下的 `*_v2.md` 或 `*_v2.html`（第一行 `Subject: ...`，正文支持 `{{company_name}}`、`{{contact_name}}` 等占位符）。
- **Google Workspace**：用企业邮箱发信，需在 Google Cloud 开通 Gmail API 并做 OAuth2 授权。

---

## 二、Google 企业邮箱授权（Gmail API）

### 1. 创建项目并启用 Gmail API

1. 打开 [Google Cloud Console](https://console.cloud.google.com/)。
2. 新建项目或选已有项目。
3. **API 和服务 → 启用 API 和服务** → 搜索 **Gmail API** → 启用。

### 2. 配置 OAuth 同意屏幕

1. **API 和服务 → 凭据 → OAuth 同意屏幕**。
2. 选择「外部」（或内部测试），填写应用名称、用户支持邮箱等，保存。
3. **已授权的网域** 可先留空；**测试用户** 里加上你的企业邮箱。

### 3. 创建 OAuth 2.0 凭据

1. **凭据 → 创建凭据 → OAuth 客户端 ID**。
2. 应用类型选 **桌面应用**，名称随意。
3. 创建后下载 **JSON**，重命名为 `credentials.02.json`，放到本目录（`邮件序列发送`）。脚本默认读取此文件名；也可在 `.env` 中设置 `GOOGLE_CREDENTIALS_JSON` 指定其他路径。

### 4. 首次运行脚本完成授权

```bash
cd 邮件序列发送
pip install -r requirements.txt
python run_sequence.py
```

首次运行会打开浏览器，用你的 **Google Workspace 账号** 登录并授权。授权成功后会在本目录生成 `token.json`，之后无需再授权。

**发件人**：邮件一律从 **授权时登录的那个 Google 账号** 发出。若要从 `liudora677@gmail.com` 发信，需用该账号完成上述 OAuth（并保证本目录使用的是该账号对应的 `credentials.02.json` / `token.json`）。

---

## 三、文件说明

| 文件 | 说明 |
|------|------|
| **发件名单 CSV**（任意文件名） | 如 `leads.csv`、`leads_130品牌.csv`、`欧洲40品牌.csv`。列：邮箱、客户名、公司名。**每次发信时在运行提示处输入当次文件名**。 |
| **睫毛邮件/v2/** | **唯一模板来源**（英文）。名单有国家时用 **Claude 实时翻译**为目标语言发送，不本地存多语言。需 ANTHROPIC_API_KEY。 |
| **状态跟踪表 CSV**（建议每批名单一个） | 如 `status_tracker.csv`、`status_tracker_130.csv`。脚本自动生成/更新：email、last_sent_at、sequence_number、**status**、**sender_account**。 |
| **`smtp_accounts.json`** | **所有 SMTP 账号**（企业邮箱若用 SMTP、Jamail、qq1～qq4 等）。格式见 smtp_accounts.example.json；**含密码，勿提交 git**。 |
| **`.env`** | 可选配置：REPLY_TO_EMAIL、MAX_EMAILS_PER_DAY、SENDER_ACCOUNTS、MAX_EMAILS_PER_ACCOUNT 等。复制 config.example.env 为 .env；**勿提交 git**。 |
| `credentials.02.json` / `credentials.json` | Google OAuth 客户端 JSON（从 Cloud Console 下载）。用 Gmail API 发信时必放本目录。 |
| `token.json` | 首次用 Gmail 授权后**自动生成**，勿提交版本库。 |
| **`.daily_send_count.json`** | 多账号轮发时脚本自动生成：记录**各账号当日已发数**，跨日自动重置。 |
| **`.tracking_store.json`** | 已读追踪数据：发信时若配置了 TRACKING_BASE_URL，脚本会写入每条发信的 tracking_id 与联系人信息；tracking_server 收到像素请求后在此记录打开次数。 |
| **tracking_server.py** | 已读追踪服务：提供 /track（像素）、/stats_opened、/export_opened、/report（网页表格）。需单独运行并保证 TRACKING_BASE_URL 指向该服务。 |
| **generate_per_customer_content.py** | 用 **Claude** 按名单批量生成每客户的「工厂介绍、环球介绍、对客户公司的理解」，输出 JSON，供发信时 `{{factory_intro}}`、`{{global_intro}}`、`{{client_understanding}}` 替换。需配置 ANTHROPIC_API_KEY。 |
| **per_customer_content.json** | 由 generate_per_customer_content.py 生成；按 email 存储每客户三块内容。发信前在 .env 设 PER_CUSTOMER_CONTENT_JSON 指向该文件。 |
| **export_leads_from_csv.py** | 从「全部客户」等 CSV 导出发件名单：映射 邮箱/称呼/识别品牌 等列为标准 邮箱、客户名、公司名，输出 run_sequence 可用 CSV。 |
| **filter_send_list_by_replied.py** | 从发件名单中剔除已回复邮箱，输出**待发名单**；可选导出**已回复名单**便于专人跟进。 |
| **validate_email_mx.py** | 对名单中邮箱做 **MX 验证**，输出带 mx_valid 列的表；可选仅导出有效邮箱名单（减少退信、保护信誉）。依赖 `pip install dnspython`。 |
| **邮件发送列表清单.md** | **发件名单与发送流程**：各脚本含义、输入、生成结果一览。 |

---

## 四、运行方式

**发件名单不固定、每次先选再发**：你会上传/准备多类客户名单 CSV（不同批次、不同市场、不同活动），**没有唯一的「默认发件列表」**。每次发信流程：**先选择或上传本批要用的名单 CSV → 再启动 run_sequence**；脚本会提示你输入当次的名单文件名和状态跟踪表文件名，无需改代码。

**脚本不写死文件名**：名单和状态跟踪表通过**运行时输入**或**命令行参数**指定，换名单不用改脚本。

```bash
cd 邮件序列发送
# 可选：source .env 或 export 环境变量
python run_sequence.py
```

运行后会提示：
- **请输入名单文件名 (直接回车使用 leads.csv):** 输入**本批**要用的 CSV 文件名（如 `leads_130品牌.csv`、`欧洲40品牌.csv`、`leads_0301.csv`），或直接回车用默认 `leads.csv`。
- **请输入状态跟踪表文件名 (直接回车使用 status_tracker.csv):** 输入**与本批名单对应**的跟踪表文件名（建议每批名单配一个 tracker，如 `status_tracker_130.csv`），或直接回车用默认。

也可用参数一次指定，无需交互：
```bash
python run_sequence.py --leads leads_0301.csv --tracker status_tracker.csv
# 或短选项
python run_sequence.py -l leads_0301.csv -t status_tracker.csv
```
自动化/定时任务时可加 `--no-prompt`，则使用默认或环境变量中的路径，不等待输入。

**名单列名保持稳定**：脚本只认「邮箱、客户名/联系人、公司名/公司」等列的一一对应关系，你上传的各类客户名单 CSV 列名可略有差异（见文件说明），只要包含邮箱与客户名/公司名即可。**每批名单可单独一个 CSV + 单独一个 tracker**，便于按批次/市场管理。

**首次使用**：请先按 **配置与执行一览** 和 **配置清单_6账号发信.md** 填好 `smtp_accounts.json`（SMTP 账号）、`.env`（可选），若用 Gmail 则放好 `credentials.json` 并运行一次完成浏览器授权生成 `token.json`。

### 环境变量（可选）

在 `.env` 或本机环境中设置：

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `LEADS_CSV` | `leads.csv` | 客户表路径。 |
| `TRACKER_CSV` | `status_tracker.csv` | 状态记录表路径。 |
| `GOOGLE_CREDENTIALS_JSON` | `credentials.02.json` | OAuth 客户端 JSON 路径。 |
| `MAX_EMAILS_PER_DAY` | `100` | 每日最多发信数。 |
| `DELAY_MIN` / `DELAY_MAX` | `120` / `460` | 两封邮件之间随机延迟（秒）。 |
| `SEQUENCE_INTERVAL_HOURS` | `30` | 同一收件人两封邮件最少间隔（小时）。 |
| `TOTAL_TEMPLATES` | `0` | 序列总封数。设为 N（如 33）时，某人发满 N 封后自动标为 **Completed** 并不再发；0 表示不限制（会沿用最后一封模板继续发）。 |
| `REPLY_TO_EMAIL` | `doraliu@unibeautycosmetics.com` | 客户点击「回复」时的收件地址（统一收件邮箱）。 |
| **`SEND_AT_LOCAL_9AM`** | `1` | 名单有「国家」列时，在对方**当地时间早上 9:00** 左右发信；无国家或未知国家则照常发。设为 `0` 关闭。 |
| **`LOCAL_HOUR_START`** / **`LOCAL_HOUR_END`** | `8` / `19` | 当地上班时间窗口（小时）；默认 8:00–19:00 发送。 |
| **`REQUEST_READ_RECEIPT`** | `1` | 是否请求**邮件回执**（MDN）。设为 `1` 时每封邮件加入读信回执请求（Disposition-Notification-To），有助于邮箱信誉与参与度信号；收件方客户端可选择是否发送回执。设为 `0` 可关闭。 |
| **`READ_RECEIPT_EMAIL`** | 同 `REPLY_TO_EMAIL` | 回执发往的邮箱；不填则使用 `REPLY_TO_EMAIL`。 |
| `ADD_FIXED_CLOSING` | `0` | 模板正文已含完整落款时保持 0，脚本不追加；需脚本自动加落款时设 `1`。 |
| `SMTP_HOST` / `SMTP_USER` / `SMTP_PASSWORD` | - | 可选。配置后使用 **SMTP 发信**（优先于 Gmail API）。另可设 `SMTP_PORT`（默认 587）、`SMTP_FROM`（默认同 SMTP_USER）。 |
| `SMTP_ACCOUNT` | - | 可选。**单账号**时填 `smtp_accounts.json` 里的账户名（如 `qq1`），本次发信用该账户。见 **发送安排说明.md**。 |
| **`SENDER_ACCOUNTS`** | - | **多账号轮发**时用。逗号分隔的账户名，如 `gmail,enterprise,jamail,qq1,qq2,qq3,qq4`。**gmail** = Gmail API（需 credentials + token），其余为 smtp_accounts 里的 key。配好后脚本自动轮换，每账号每天不超过 MAX_EMAILS_PER_ACCOUNT。 |
| **`MAX_EMAILS_PER_ACCOUNT`** | `100` | 多账号轮发时，**每个账号**每天最多发多少封。 |
| **`MAX_EMAILS_PER_DAY`** | `100` | 每天**总共**最多发多少封。多账号时建议设为 6×100=600。 |
| **`USE_ACCOUNT_BINDING`** | `1` | 是否按名单绑定发件账号（谁的客户就用谁的后缀、全程同一账号）。1=开启：前 100→Gmail，接下来 100→企业邮箱，再 300→QQ 轮询；0=仅按余量轮换。 |
| **`ACCOUNT_TIER_GMAIL`** / **`ACCOUNT_TIER_ENTERPRISE`** / **`ACCOUNT_TIER_QQ_COUNT`** | `100`/`100`/`300` | 绑定策略下各档人数：前 N 人 Gmail，接下来 N 人企业邮箱，再 300 人 QQ 轮询。 |
| **`TRACKING_BASE_URL`** | - | 已读追踪：填你部署的 tracking_server 公网地址（如 `https://your-domain.com`），发信时会在每封邮件中插入 1×1 像素，客户打开即记录。**QQ/企业邮箱发件同样支持**。不填则不插入像素。 |
| **`TRACKING_STORE`** | 同目录 `.tracking_store.json` | 与 tracking_server 共用的存储文件路径；一般无需改。 |
| **`PER_CUSTOMER_CONTENT_JSON`** | - | 每客户预生成内容 JSON 路径（由 **generate_per_customer_content.py** 用 Claude 批量生成）。配置后模板中的 `{{factory_intro}}`、`{{global_intro}}`、`{{client_understanding}}` 会从该文件按邮箱替换。 |
| `SKIP_REPLY_CHECK` | - | 设为 `1`/`true` 时**仅测试用**：跳过「已回复则跳过」逻辑。**使用 SMTP 时不会查收件箱**，相当于仅按 tracker 状态发信。 |

---

## 五、逻辑摘要

1. **读取名单**：从**当次指定的名单 CSV**（运行时所选文件名）解析邮箱、客户名、公司名（支持多列名）；不固定为 leads.csv，每批可用不同文件。
2. **称呼**：模板中 `{{contact_name}}`、`{{company_name}}` 替换为每行客户名、公司名，开头即「客户名 + 公司名」。
3. **状态与间隔**：`status_tracker.csv` 记录每人上次发送时间、序列序号、状态。只有 `last_sent_at + 30 小时 < 当前时间` 且状态非 Replied/Manual_Exit 才发下一封。
4. **客户回复即自动退出（重要）**：每发前用 Gmail API 搜索收件箱「来自该邮箱」的邮件；若搜到则视为已回复，将此人标为 Replied，**永久不再发序列邮件**。请勿关闭此逻辑。
5. **手动移出**：在 `status_tracker.csv` 中删掉该行或将 status 改为 `Manual_Exit`，下次运行即不再发此人。
6. **限速**：两封之间随机延迟 120–460 秒；当日已发数达到上限则不再发（单账号默认 100；多账号见 `MAX_EMAILS_PER_DAY`、`MAX_EMAILS_PER_ACCOUNT`）。
7. **多账号轮发**：设置 `SENDER_ACCOUNTS=gmail,enterprise,jamail,qq1,qq2,qq3,qq4` 后，脚本会从这些账号发信，每账号每天不超过 `MAX_EMAILS_PER_ACCOUNT`（默认 100），总发信数不超过 `MAX_EMAILS_PER_DAY`（如 600）。各账号当日已发数记录在 `.daily_send_count.json`。
8. **跟进策略（谁的客户就用谁的发件后缀）**：开启 `USE_ACCOUNT_BINDING=1`（默认开启）时，**按名单顺序**为联系人绑定发件账号，且**全程同一账号**，不中途换号：**前 100 人**全程用 **Gmail**，**接下来 100 人**全程用 **企业邮箱**，**再 300 人**用 **QQ**（qq1～qq4 轮询）。绑定结果存在 `status_tracker.csv` 的 **sender_account** 列；只有移出名单（Replied/Manual_Exit/Completed）后该联系人才不再发。若某账号今日已满，该账号绑定的联系人会跳过今日、不换其他账号发。
9. **已读追踪（QQ/企业邮箱发件也能看打开次数）**：在 `.env` 中配置 **TRACKING_BASE_URL**（指向你部署的 tracking_server 公网地址）后，每封邮件会插入 1×1 追踪像素；客户打开邮件即请求该像素，**打开次数**会写入 `.tracking_store.json`。你每三天可做一次检查：**表格** — 打开 `http://你的服务/report` 或下载 `http://你的服务/export_opened` 得到 CSV；**数据接口** — 调用 `GET /stats_opened` 得汇总、`GET /export_opened` 得明细。详见下方「邮件打开统计（每三天检查）」。
10. **邮件回执（MDN）**：默认开启（`REQUEST_READ_RECEIPT=1`）。每封邮件会加入 **Disposition-Notification-To**（及 X-Confirm-Reading-To），请求收件方客户端在「已读」时发回回执到 `READ_RECEIPT_EMAIL`（默认与统一收件邮箱一致）。有助于提升邮箱信誉与参与度信号；若不需要可设 `REQUEST_READ_RECEIPT=0`。
11. **序列发满**：若设置 `TOTAL_TEMPLATES=N`，某人发满 N 封后 status 自动标为 **Completed**，之后不再对其发信。
12. **称呼兜底**：客户名为空 → Dear 公司名,；公司名为空 → Dear 客户名,；都有则 Dear 公司名 客户名,。

---

## 五.1 业务流程与注意事项（逻辑闭环）

| 环节 | 说明 |
|------|------|
| **名单来源** | 会有多类名单 CSV（如 130 品牌、欧洲 40 品牌、新品推广名单等）。从 mx_valid_only.xlsx 或验证后 CSV 导出 邮箱、客户名、公司名 三列，按批次/市场存为不同文件（如 `leads_130品牌.csv`、`欧洲40品牌.csv`）。**每次发信前选择当次要用的文件，运行 run_sequence 时在提示处输入该文件名**。 |
| **首次运行** | 无 `status_tracker.csv` 时脚本会按 leads 自动生成，所有人 sequence_number=0、status=Active；随后按 30h 间隔与每日 100 封上限发信。 |
| **日常运行** | 每次执行：读 leads + tracker → 筛出「未回复、未手动移出、未 Completed、间隔≥30h」的人 → 按序发下一封并回写 tracker。 |
| **回复** | 发前检测收件箱是否已有该客户来信，有则标 Replied 并永久不再发。 |
| **退订** | 当前为 mailto 链接，无自动回写。收到客户退订回复后，请在 `status_tracker.csv` 中将该人 **status 改为 Manual_Exit**（或删行），下次运行即不再发。 |
| **发信失败** | 发送异常时不更新 last_sent_at/sequence_number，下次会重试同一封。若某邮箱长期失败，**可直接从 leads 与 status_tracker 中移除该行**，或将该人在 tracker 中标 **Manual_Exit** 避免反复重试。 |
| **统一收件地址** | 发件地址可以是多个（多账号），客户回复统一回到 **doraliu@unibeautycosmetics.com**。本脚本在每封邮件中设置 **Reply-To** 为该邮箱，客户点「回复」即进入该收件箱；多账号时请确保该邮箱已配置为统一查收或转发。 |
| **邮件回执（邮箱信誉）** | 默认开启：每封邮件请求读信回执（MDN），回执发往统一收件邮箱。有助于提升发件域名/邮箱信誉与参与度；无需时可设 `REQUEST_READ_RECEIPT=0`。 |
| **leads 与 tracker** | tracker 会随 leads 自动追加新邮箱；从 leads 中删掉某人后，脚本不会给该人发信（因 em not in lead_by_email），但 tracker 中该行仍保留，便于保留历史记录。 |
| **发满 N 封** | 设置 `TOTAL_TEMPLATES=33`（或你的模板总数）后，某人发满 33 封即标 Completed，不再占用配额。 |

---

### 五.1.1 邮件回执（MDN）与邮箱信誉

脚本默认开启**邮件回执请求**（MDN，Message Disposition Notification）：在每封发出的邮件中加入 `Disposition-Notification-To` 和 `X-Confirm-Reading-To` 头，请求收件方邮件客户端在「已读」时向指定邮箱发回回执。这有助于：

- **邮箱/域名信誉**：部分服务商会将「请求回执 + 合规发信」视为正面信号。
- **参与度信号**：若收件方允许发送回执，你可收到「已读」通知，便于后续跟进。

**说明**：回执是否真的发回由收件方客户端和用户设置决定（很多客户端默认不自动发回执）；本脚本只负责在发信时加入请求。

| 配置 | 说明 |
|------|------|
| `REQUEST_READ_RECEIPT=1`（默认） | 每封邮件请求读信回执。 |
| `REQUEST_READ_RECEIPT=0` | 关闭回执请求。 |
| `READ_RECEIPT_EMAIL` | 回执发往的邮箱；不填则使用 `REPLY_TO_EMAIL`（统一收件邮箱）。 |

回执会进入你指定的邮箱（默认与客户回复同一邮箱），可在收件箱中筛选或打标签便于统计。

---

## 五.2 邮件打开统计（每三天检查）

即使用 **QQ 邮箱 / 企业邮箱** 发件，也可以统计「每个客户打开邮件多少次、最后打开时间」。

1. **开启追踪**：在 `.env` 中设置 **TRACKING_BASE_URL** 为你的追踪服务地址（例如 `https://track.yourdomain.com` 或内网穿透后的地址）。发信脚本会在每封邮件中插入 1×1 像素，客户打开即请求该地址，打开次数写入 `.tracking_store.json`。
2. **运行追踪服务**：在本目录执行 `python tracking_server.py`（默认端口 8765）；若部署到服务器，需保证与 TRACKING_BASE_URL 一致且 `/track/<id>` 可被公网访问。
3. **每三天查看方式**：
   - **网页表格**：浏览器打开 `http://你的服务/report`（或 `/`），可看到「邮箱、联系人、公司、打开次数、最后打开时间」表格。
   - **下载 CSV**：访问 `http://你的服务/export_opened` 或 `curl -o opened_report.csv "http://你的服务/export_opened"`，得到同一份数据的 CSV，便于 Excel 分析。
   - **接口取数**：`GET /stats_opened` 返回 JSON 汇总（如 `contacts_with_opens`、`total_opens`）；`GET /export_opened` 返回 CSV 明细。

存储文件与 run_sequence 共用 **.tracking_store.json**（可由 TRACKING_STORE 环境变量指定路径）。

---

## 五.3 每客户个性化内容（工厂介绍 + 环球介绍 + 对客户公司的理解）

开发信中「工厂介绍、环球介绍、对客户公司的理解」可以**按客户单独生成**；「新品类的介绍、市面上流行产品介绍」由你在模板里固定写好。

**步骤：**

1. **安装 Claude 依赖**：`pip install anthropic`（已加入 requirements.txt）。
2. **配置 API Key**：在 `.env` 中设置 `ANTHROPIC_API_KEY=sk-ant-...`（从 Anthropic 控制台获取）。
3. **准备名单**：例如 40 个品牌的 CSV，至少含「邮箱、客户名、公司名」列。
4. **批量生成**：
   ```bash
   cd 邮件序列发送
   python generate_per_customer_content.py --leads leads_40.csv
   ```
   会为每个客户调用 Claude 生成三块英文内容并写入 `per_customer_content.json`（可用 `-o` 指定输出路径）。
5. **发信时使用**：在 `.env` 中设置 `PER_CUSTOMER_CONTENT_JSON=per_customer_content.json`（或你的输出路径）。在邮件模板中写入占位符：
   - `{{client_understanding}}`：对该客户公司的理解与开场
   - `{{factory_intro}}`：工厂介绍
   - `{{global_intro}}`：环球/国际业务介绍  
   发信时脚本会按收件人邮箱从 JSON 中取对应内容替换。  
   **新品类的介绍、流行产品介绍**：直接写在模板里（不占位符），和上述三块一起组成正文。

---

## 六、SPF / DKIM（减少进垃圾箱）

*若你已在域名/Google Workspace 中配置过 SPF、DKIM，可跳过本节。*

见同目录 **SPF_DKIM_配置说明.md**。Google Workspace 发信只需在 Admin 中为域名启用 DKIM，并在 DNS 添加对应记录；SPF 一般为 `include:_spf.google.com`。配置好后可显著提高进收件箱率。

---

## 七、大表「D 列之后」提取客户名/公司名

若客户表不是标准「邮箱、客户名、公司名」三列，而是 D 列之后合并在一列（或需要从多列拆出）：

- 可用 pandas 读 Excel/CSV，对 D 列之后的单元格用**正则或分列**拆出「公司名」「客户名」，再生成标准三列写入新的 `leads.csv` 供本脚本使用。
- 示例指令（交 Cursor/Claude 执行）：  
  「读 xxx.xlsx，把 D 列之后的内容按规则拆成 客户名、公司名 两列，和原有邮箱列合并成 leads.csv，列名：邮箱、客户名、公司名。」

本脚本只认 `leads.csv` 的列名，不关心原始表结构，预处理一步完成即可。

**从 mx_valid_only.xlsx 做 leads：** 若名单来自 MX 验证结果或框架中的「发信名单」，导出时保留三列即可：**邮箱**、**客户名**（对应 mx_valid_only 的「称呼」或「全名」）、**公司名**（对应「识别品牌」）。质量分类、国家等可保留在源表，本脚本仅用邮箱+客户名+公司名。

---

## 测试发信（第一封 = v2/02_复购不走样）

- **第一封邮件正文**：来自 **`睫毛邮件/v2/02_复购不走样_v2.md`**（Subject: Your bestseller shouldn't drift…）。
- **发件人**：由授权账号决定；若要从 `liudora677@gmail.com` 发出，用该账号完成 OAuth。
- **试发一封给自己**：  
  1. `leads.csv` 只保留一行，邮箱填你要收信的地址（如 `doraliu@unibeautycosmetics.com`）。  
  2. 删除或清空 `status_tracker.csv`（若有）。  
  3. 若收件箱里已有该地址的来信会被视为「已回复」而跳过，可设 `SKIP_REPLY_CHECK=1` 仅本次跳过回复检测：  
     `SKIP_REPLY_CHECK=1 python run_sequence.py`  
  4. 到收件箱查看是否收到，并确认称呼、正文无误。

---

## 补充功能：已读追踪与模板图片插入

以下能力在 **完整版（edm_engine + FastAPI）** 中提供；本脚本为本地简化版，部分能力需对接完整版或自行扩展。

### 已读追踪（完整版）

完整版在每封邮件 HTML 底部嵌入 1×1 透明像素，收件人打开时请求 `/track/{id}`，从而更新「已读时间」「已读次数」。

- **限制**：Gmail、Apple Mail 等常屏蔽远程图片，实际追踪到的打开率约为真实值的 30–60%，已读数据仅供参考。
- **接口**（需在完整版 `api.py` 中实现）：
  - `GET /export_opened`：导出所有打开过邮件的联系人（CSV），含邮箱、称呼、公司名、已读次数、已读时间等；按已读次数降序，**打开次数多的人意向高**，可优先人工跟进。
  - `GET /stats_opened`：已读统计摘要（总联系人、已追踪到打开数、追踪打开率等）。
- **建议**：每周导出一次，筛选「已读次数 ≥ 2」的联系人优先 LinkedIn/WhatsApp 跟进，并在名单中将其标为 `Manual_Exit` 停止自动序列。

**如何查看「已读次数」与导出名单（仅完整版，建议用 curl 只导出目标、防内存过大）：**  
完整版（edm_engine + FastAPI）部署并启动后，**一律用 curl 请求接口**，避免浏览器加载大表：

```bash
# 1. 查看已读统计（仅摘要，不拉全量）
curl -s http://localhost:8000/stats_opened

# 2. 导出已读名单（只导出「打开过邮件」的目标联系人，流式下载到本地，不占大内存）
curl -s http://localhost:8000/export_opened -o opened_$(date +%Y%m%d).csv
```

导出的 CSV 已按「已读次数」降序，用 Excel 打开后筛选 **已读次数 ≥ 2** 作为跟进目标，将对应邮箱在 contacts.csv / status_tracker 中标为 **Manual_Exit** 并优先人工跟进。  
本脚本（邮件序列发送）**无**已读追踪与上述接口，若需「已读次数」与导出能力，请部署 **edm_engine** 或自建 `/track` 服务后在邮件 HTML 中插入追踪 pixel。

### 模板图片插入（本脚本可用）

- **插入方式**：在模板里用 **Markdown 语法** 写：`![描述](https://你的图片地址)`。本脚本把正文转 HTML 时会自动变成 `<img>`，并加上宽度/居中样式，**无需改 run_sequence.py**。
- **不推荐**：Base64 内嵌会让邮件体积明显增大，影响发送速度与部分客户端表现。
- **图床可选**：Google Drive（需转为直链）、Cloudflare Images、Imgur、或自有 FastAPI 的 `/static` 目录。
- **Google Drive 直链**：分享链接形如 `https://drive.google.com/file/d/【FILE_ID】/view?usp=sharing`，可改为 `https://drive.google.com/uc?export=view&id=【FILE_ID】` 作为图片 URL。
- **尺寸建议**：Banner 约 600×300px（&lt;200KB），产品图约 600×400px（&lt;300KB），单封邮件图片总大小建议 &lt;500KB，过大易被判为垃圾邮件。

详见：**UniBeauty_补充功能_已读追踪与图片插入.md**（完整版 api.py/engine.py 的修改示例与接口代码）。
