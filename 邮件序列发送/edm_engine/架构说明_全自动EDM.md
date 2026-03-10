# 东南亚假睫毛全自动 EDM 销售流水线 — 架构说明

可把本文直接喂给 Cursor / Claude Code，用于维护或扩展本引擎。

---

## 一、系统核心组件 (Tech Stack)

| 角色 | 实现 |
|------|------|
| **数据仓库** | Google Sheets（唯一真相源，支持手机端修改，拒绝本地 CSV） |
| **大脑** | Gemini 1.5 Pro / Flash（逻辑判断、模拟真人、动态生成个性化开场白） |
| **物理通道** | Google Workspace (Gmail API)，多影子域名轮询分摊负载 |
| **执行引擎** | Python：内存渲染，发完即焚，本地零邮件存储 |

---

## 二、业务逻辑全链路

### 1. 数据预处理层 (Data Ingestion)

- 脚本通过 **Google Sheets API** 读取客户表（或先用 `prep_xlsx_to_sheet.py` 从 Excel 的 D 列及之后拆出 `Contact_Name`、`Company_Name`，导入 Sheet）。
- 表头：`邮箱, 客户名, 公司名, 状态, 上次发送时间, 序列阶段, 发件邮箱`。
- 初始状态：`Pending`。

### 2. 动态内存渲染层 (Zero-Storage Rendering)

- 读取模板 A/B/C（对应 Day1 / Day2.5 / Day4）。
- **Gemini** 针对每个客户根据公司名生成一句**个性化开场白**（如「看到你们在吉隆坡的店面扩张很快...」）。
- 在 Python 内存中合成完整邮件（替换 `{{contact_name}}`、`{{company_name}}`、`{{gemini_opening}}`），**不写入硬盘**。

### 3. 智能发送与节流

- 单号每天限制 100 封；多发件人轮询（如 `sender1@unilash.com`, `sender2@unibeautylash.com`）。
- 两封信之间随机休眠 120–300 秒。

### 4. 36 小时滚动序列 (Sequence Engine)

- 运行前对比 `上次发送时间`。
- 条件：`(current_time - last_sent_time >= 36h) & (status != 'Replied')` 才触发下一封。
- 序列阶段：1 = Day1 首联，2 = Day2.5 价值传递，3 = Day4 最后提醒。

### 5. 自动检测与剔除 (Auto-Exit)

- 发信前调用 Gmail API 搜索收件箱 `from:{customer_email}`。
- 若发现回信，则在 Google Sheet 中将该行状态改为 `Replied`，**永久剔除自动化序列**。

---

## 三、OpenClaw / 外部调度与 API

引擎提供 HTTP API，便于 OpenClaw 或定时任务触发运行、查询状态：

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/run` | 触发一轮发信；返回 `sent`、`skipped_replied`、`skipped_interval`、`errors` 等 |
| GET | `/status` | 最近一次运行的统计与时间 |
| GET | `/health` | 健康检查 |

**启动 API 服务：**

```bash
cd 邮件序列发送/edm_engine
uvicorn api:app --host 0.0.0.0 --port 8000
```

**OpenClaw 调用示例：**

```bash
# 触发一轮发信
curl -X POST http://localhost:8000/run

# 查询状态
curl http://localhost:8000/status
```

---

## 四、文件清单

| 文件 | 作用 |
|------|------|
| `engine.py` | 核心引擎：Sheets 读写、Gemini 开场白、内存渲染、Gmail 多发件人、36h 序列、回信检测写回 Sheet |
| `api.py` | FastAPI：`/run`、`/status`、`/health`，供 OpenClaw 或 cron 调用 |
| `template_a.txt` / `template_b.txt` / `template_c.txt` | 三阶段邮件模板 |
| `prep_xlsx_to_sheet.py` | 从 Excel D 列及之后拆出客户名/公司名，输出可导入 Sheet 的 CSV |
| `config.example.env` → `.env` | SHEET_ID、GEMINI_API_KEY、SENDER_EMAILS 等 |

---

## 五、架构优势

1. **物理确定性**：用谷歌原生权重，避免第三方群发平台被封。
2. **极度轻量**：本地不存任何生成的邮件内容，数据都在云端同步。
3. **高转化**：Gemini 生成的开场白比固定模板更易提回复率。
4. **影子策略**：多域名轮询，单号异常不影响主业务。
