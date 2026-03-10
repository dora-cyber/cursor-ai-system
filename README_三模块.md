# UniBeauty 邮件系统 — 三个完全独立模块

| 模块 | 作用 | 路径 |
|------|------|------|
| **1_邮件检测** | MX 验证，筛无效邮箱，输出有效联系人 | `cursor——ai系统构建/1_邮件检测/` |
| **2_写作生成** | 思路 + 内容蓄水池 → 完整邮件 | `cursor——ai系统构建/2_写作生成/` |
| **3_邮件群发** | 审阅 → 发送，退信停发，打开统计 | `cursor——ai系统构建/3_邮件群发/` |

三个模块**完全独立**，互不依赖，可单独使用。

---

## 1_邮件检测

- **输入**：`输入/` 放 联系人.csv
- **输出**：`输出/mx_valid_only.xlsx`、`输出/目标联系人_占位符.csv`
- **命令**：`python mx_verify.py` → `python prepare_contacts.py 输出/mx_valid_only.xlsx --no-verify`

## 2_写作生成

- **输入**：`输入/思路.txt` 或命令行给思路
- **输出**：`输出/邮件_xxx.md`
- **命令**：`python run.py` 或 `python custom_generate.py "你的思路"`
- **配置**：`.env` 中 `ANTHROPIC_API_KEY`

## 3_邮件群发

- **输入**：`输入/待发邮件.csv`（邮箱,主题,正文）
- **流程**：`python import_emails.py` → `python review.py` → `python send.py`
- **打开统计**：`python tracking_server.py` → 打开 http://localhost:8765/report
- **配置**：`.env` 中 `GMAIL_APP_PASSWORD`
