# 邮件序列发送 — 完整执行 Workflow

以 **liudora677@gmail.com → doraliu677@foxmail.com** 为例，客户 **Rachel @ Brand A Beauty**，内容基于 `睫毛邮件/03_Export_Compliance_and_Global_Support.md`，语言**泰语**。

---

## 一、Workflow 总览（每步结束后自动启动什么、何处需你确认）

```
┌─────────────────────────────────────────────────────────────────────────────┐
│ Step 0：前置准备（你手动完成，无自动触发）                                      │
│   • 确认 credentials.02.json 为 liudora677@gmail.com 的 OAuth 客户端           │
│   • 首次运行会打开浏览器，用 liudora677@gmail.com 登录授权 → 生成 token.json    │
└─────────────────────────────────────────────────────────────────────────────┘
                                        │
                                        ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│ Step 1：准备名单 + 模板                                                        │
│   • 名单：leads_测试_Rachel.csv（邮箱、客户名、公司名）                          │
│   • 模板：email_template.txt ← 泰语版 03_Export_Compliance 内容                  │
│   【你确认】名单和模板无误后，执行 Step 2                                        │
└─────────────────────────────────────────────────────────────────────────────┘
                                        │
                                        ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│ Step 2：运行 run_sequence.py                                                  │
│   命令：python run_sequence.py -l leads_测试_Rachel.csv -t status_tracker_测试.csv  │
│   脚本会提示名单/ tracker 文件名（若已用参数则直接开始）                           │
│   【你确认】提示中的名单文件名为 leads_测试_Rachel.csv，回车继续                   │
└─────────────────────────────────────────────────────────────────────────────┘
                                        │
                                        ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│ Step 3：Gmail 授权（若 token.json 不存在或已过期）                             │
│   • 自动打开浏览器，用 liudora677@gmail.com 登录                                │
│   • 授权后自动写回 token.json                                                  │
│   【你确认】在浏览器中完成 OAuth 授权                                            │
└─────────────────────────────────────────────────────────────────────────────┘
                                        │
                                        ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│ Step 4：发信前检查（脚本自动执行）                                              │
│   • 检查收件箱是否已有 doraliu677@foxmail.com 的回复 → 有则跳过                   │
│   • 读取今日已发数、间隔                                                        │
│   【无确认】全自动                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
                                        │
                                        ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│ Step 5：发送邮件                                                               │
│   • 从 liudora677@gmail.com 发送至 doraliu677@foxmail.com                      │
│   • 主题、正文为泰语版 03_Export_Compliance                                    │
│   • 称呼：Dear Brand A Beauty Rachel,                                          │
│   【无确认】发完即进入 Step 6                                                   │
└─────────────────────────────────────────────────────────────────────────────┘
                                        │
                                        ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│ Step 6：完成                                                                  │
│   • 更新 status_tracker_测试.csv（last_sent_at、sequence_number）               │
│   • 提示「4. 完成。状态已写入 status_tracker.csv。」                             │
│   【你确认】在 doraliu677@foxmail.com 收件箱查看是否收到泰语邮件                   │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 二、何处需要你确认（汇总）

| 步骤 | 你的操作 |
|------|----------|
| Step 0 | 将 credentials.02.json 放在「邮件序列发送」目录；首次运行完成 liudora677@gmail.com 的 OAuth 授权 |
| Step 1 | 确认 `leads_测试_Rachel.csv`、`email_template.txt`（泰语 03 内容）已就绪 |
| Step 2 | 执行命令，若脚本提示「请输入名单文件名」则输入 `leads_测试_Rachel.csv` 并回车 |
| Step 3 | 若弹出浏览器，用 liudora677@gmail.com 完成授权 |
| Step 6 | 在 doraliu677@foxmail.com 收件箱检查是否收到邮件 |

---

## 三、本案例用到的文件（已生成）

| 文件 | 说明 |
|------|------|
| `leads_测试_Rachel.csv` | 单行：doraliu677@foxmail.com, Rachel, Brand A Beauty（格式同 40客户开发信_名单模板） |
| `睫毛邮件/v2/*_v2.md` | **模板唯一来源**；本案例为通用英文序列，泰语等本地化需后续在 v2 中增语言版本。 |

### Step 1 详细操作（本案例）

```bash
cd 邮件序列发送

# 模板已统一来自 睫毛邮件/v2，无需自建 email_template.txt
# 确认 .env 中 SENDER_ACCOUNTS=gmail，或仅用 Gmail 发信
# 确认 credentials.02.json 为 liudora677@gmail.com 的 OAuth 客户端
```

---

## 四、一键执行命令（本案例）

```bash
cd 邮件序列发送

# 模板来自 睫毛邮件/v2，第 1 封为 02_复购不走样_v2.md
# 试发时若担心「已回复检测」跳过自己，可加：
SKIP_REPLY_CHECK=1 python run_sequence.py -l leads_测试_Rachel.csv -t status_tracker_测试.csv
```

- **发件人**：liudora677@gmail.com（需 credentials.02.json 为该账号的 OAuth 客户端）
- **收件人**：doraliu677@foxmail.com
- **内容**：睫毛邮件/v2 第 1 封（02_复购不走样），称呼 Dear Brand A Beauty Rachel,

---

## 五、其他流程（个性化 3 封、名单导出、MX 验证）的触发关系

| 流程 | 第一步 | 完成后自动/手动 | 需你确认的环节 |
|------|--------|------------------|----------------|
| **模板序列（本案例）** | 准备名单 + 模板 | 运行 run_sequence → 直接发信 | 名单文件名、OAuth、收件确认 |
| **个性化 3 封** | 准备名单 CSV | 运行 generate_personalized_emails → 生成 send_queue | 生成内容是否满意；再运行 send_personalized_sequence 发信 |
| **从全部客户导出** | 有 全部客户.csv | 运行 export_leads_from_csv → 得到 leads_xxx.csv | 输出列映射是否正确 |
| **过滤已回复** | 有名单 + 已回复邮箱列表 | 运行 filter_send_list_by_replied → 得到待发名单 | 待发名单行数是否合理 |
| **MX 验证** | 有名单 CSV | 运行 validate_email_mx → 得到带 mx_valid 表 + 可选有效名单 | 是否用 --valid-only 导出 |
