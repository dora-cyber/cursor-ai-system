# 3. 邮件群发 — 独立模块

**作用**：审阅、发送邮件，退信自动停发，打开统计。

## 输入

- `输入/待发邮件.csv`：列 `邮箱,主题,正文`（可选：联系人,公司名,序列日,计划发送日）
- 或通过 import_emails.py 从其他来源导入
- **序列发送**：若有「序列日」「计划发送日」，同一人 4 封邮件按计划日依次发送（默认隔天发一封）

## 使用流程

```bash
cd 3_邮件群发

# 1. 在 输入/ 放 待发邮件.csv，导入为草稿
python import_emails.py

# 2. 审阅（Y放行 / E编辑 / S跳过）
python review.py

# 3. 发送
python send.py

# 预览不真发
python send.py --dry-run
```

## 打开统计

```bash
python tracking_server.py
# 打开 http://localhost:8765/report
# 导出 CSV: http://localhost:8765/export_opened
```

## 配置

### 发信方式（均免费）

系统按优先级依次尝试以下方式，**任选其一即可**：

| 方式 | 说明 | 是否收费 |
|-----|------|---------|
| **Gmail SMTP（推荐）** | `.env` 配置 `GMAIL_APP_PASSWORD`（16 位应用专用密码） | **免费** |
| Gmail API OAuth | 复用「邮件序列发送」的 `credentials.02.json` + `token.json` | **免费**（token 只是授权凭证） |
| 第三方 SMTP | 复用「邮件序列发送」的 `smtp_accounts.json`（Foxmail/QQ 等） | 视邮箱服务商而定 |

**Gmail App Password 获取**：Google 账号 → 安全 → 两步验证（开启后）→ 应用专用密码 → 生成 16 位密码。

### .env 示例

在目录下新建 `.env`：
```
GMAIL_ADDRESS=your@email.com
GMAIL_APP_PASSWORD=16位应用专用密码
```

可选（打开追踪需公网部署）：
```
TRACKING_BASE_URL=https://track.yourdomain.com
```
