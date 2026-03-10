# 东南亚假睫毛全自动 EDM 引擎

**架构：数据在云端、大脑在 AI、执行在内存、痕迹在发件箱。**

- **数据仓库**：Google Sheets（唯一真相源，手机可改）
- **大脑**：Gemini 1.5 实时生成个性化开场白
- **通道**：Gmail API，多影子域名轮询发信
- **执行**：Python 内存渲染，不发信内容落盘

---

## 一、环境与依赖

```bash
cd 邮件序列发送/edm_engine
pip install -r requirements.txt
cp config.example.env .env
# 编辑 .env：SHEET_ID, GEMINI_API_KEY, SENDER_EMAILS 等
```

---

## 二、Google 配置

1. **Cloud Console** 启用 **Gmail API** 与 **Google Sheets API**，创建 OAuth 2.0 桌面客户端，下载 `credentials.json` 放到本目录。
2. 首次运行会打开浏览器完成授权，生成 `token.json`（Gmail + Sheets 共用）。
3. **Google Sheet**：新建表格，表头为  
   `邮箱, 客户名, 公司名, 状态, 上次发送时间, 序列阶段, 发件邮箱`  
   把 URL 里的 ID 填入 `.env` 的 `SHEET_ID`。

---

## 三、数据预处理（D 列拆分）

若你的名单在 Excel（如「假睫毛客户精筛表.xlsx」）且客户名/公司名在 D 列及之后：

```bash
python prep_xlsx_to_sheet.py /path/to/假睫毛客户精筛表.xlsx --output leads_for_sheet.csv
```

将生成的 `leads_for_sheet.csv` 导入到上述 Google Sheet，即完成「数据在云端」。

---

## 四、运行方式

### 1. 命令行直接跑

```bash
python engine.py
```

按 36h 序列、回信检测、单号每日 100 封、120–300 秒间隔执行，结果打印到终端。

### 2. 通过 API（给 OpenClaw 或定时任务用）

```bash
uvicorn api:app --host 0.0.0.0 --port 8000
```

- **POST /run**：触发一轮发信，返回本轮的 sent / skipped_replied / skipped_interval / errors 等。
- **GET /status**：最近一次运行的统计与时间。
- **GET /health**：健康检查。

OpenClaw 或 cron 可定时调用 `POST /run` 实现「每天点一下」或全自动跑。

---

## 五、逻辑摘要

| 项目 | 说明 |
|------|------|
| 序列阶段 | 1=Day1 首联，2=Day2.5 价值传递，3=Day4 最后提醒；每阶段间隔 ≥36h |
| 自动退出 | 发前用 Gmail API 搜收件箱 `from:{该客户邮箱}`，若已有回信则 Sheet 状态改为 Replied，永久剔除 |
| 发件人 | `SENDER_EMAILS` 逗号分隔多邮箱，脚本轮询发送；每账号每日上限 100 封 |
| 模板 | `template_a.txt` / `template_b.txt` / `template_c.txt`，支持 `{{contact_name}}`、`{{company_name}}`、`{{gemini_opening}}` |

---

## 六、手动移出

在 Google Sheet 中把该行的「状态」改为 `Replied` 或删掉该行，脚本即不再对其发信。
