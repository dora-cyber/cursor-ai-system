# UniBeauty EDM — QQ邮箱 SMTP 接入文档

> **说明：** 本文档原为 edm_engine（api.py + engine.py）编写。若你用的是 **邮件序列发送**（run_sequence.py），无需改 config/engine，只需按 **发送安排说明.md 第 5 节** 把 QQ 填进 **smtp_accounts.json**，运行时加 `SMTP_ACCOUNT=qq1` 即可。下面第一步、第二步（开启 SMTP、获取授权码、可选转发）两种方式通用。

---

## 系统概览（更新后）

| 账号 | 协议 | 每日上限 | 风险提示 |
|------|------|---------|---------|
| doraliu@unibeautycosmetics.com | Gmail API | 100封 | 低，企业域名信誉好 |
| 你的QQ邮箱@qq.com | SMTP | 100封 | 中高，国际客户进垃圾箱概率30-50% |
| **合计** | | **200封/天** | |

> ⚠️ QQ邮箱发送给欧美澳客户时，进垃圾箱概率较高。建议优先把企业邮箱的100封配额分配给质量分类为A级的客户，QQ邮箱发B/C级客户。

---

## 第一步：QQ邮箱开启SMTP并获取授权码【你来操作】

1. 用电脑浏览器登录 **mail.qq.com**
2. 点右上角**设置** → **账户**
3. 往下滚动找到「POP3/IMAP/SMTP/Exchange/CardDAV/CalDAV服务」
4. 找到「SMTP服务」一行，点**开启**
5. 按提示用手机发短信验证
6. 验证完成后页面会显示一串**授权码**（格式类似 `abcdabcdabcd`）
7. **立即复制保存**，页面关闭后不再显示

> ⚠️ 授权码不是你的QQ密码，是单独生成的16位字母串，专门用于第三方软件登录。

---

## 第二步：QQ邮箱设置自动转发【你来操作】

让客户回复QQ邮箱的邮件自动转发到企业邮箱：

1. QQ邮箱 → **设置** → **收信规则**
2. 点「新建规则」
3. 条件：**所有邮件**
4. 执行：**转发到** → 填入 `doraliu@unibeautycosmetics.com`
5. 勾选「同时保留原邮件」
6. 保存

设置完成后，所有发到QQ邮箱的回复会自动转发到企业邮箱，你只需要看一个收件箱。

---

## 第三步：更新 .env 配置文件（edm_engine 用）

在现有 `.env` 基础上新增以下内容：

```
# QQ邮箱 SMTP 配置
QQ_EMAIL=你的QQ号@qq.com
QQ_AUTH_CODE=你的授权码（第一步获取的）
QQ_SMTP_HOST=smtp.qq.com
QQ_SMTP_PORT=587
QQ_DAILY_LIMIT=100
```

---

## 第四步：更新 config.py（edm_engine 用）

在现有 `config.py` 末尾新增：

```python
# QQ邮箱 SMTP 配置
QQ_EMAIL       = os.getenv('QQ_EMAIL', '')
QQ_AUTH_CODE   = os.getenv('QQ_AUTH_CODE', '')
QQ_SMTP_HOST   = os.getenv('QQ_SMTP_HOST', 'smtp.qq.com')
QQ_SMTP_PORT   = int(os.getenv('QQ_SMTP_PORT', 587))
QQ_DAILY_LIMIT = int(os.getenv('QQ_DAILY_LIMIT', 100))
```

同时把原来的发件账号配置更新为支持两个账号：

```python
# 发件账号列表（格式：账号类型_邮箱地址）
# gmail = 走 Gmail API
# smtp  = 走 SMTP
SENDER_ACCOUNTS = [
    {'type': 'gmail', 'email': SENDER_EMAIL,  'limit': MAX_PER_DAY},
    {'type': 'smtp',  'email': QQ_EMAIL,       'limit': QQ_DAILY_LIMIT},
]
```

---

## 第五步：更新 engine.py（edm_engine 用）

（略：见原文档或 edm_engine 仓库内说明。）

---

## 日常注意事项

| 场景 | 处理方式 |
|------|---------|
| QQ邮箱授权码过期 | 重新去QQ邮箱设置里生成新授权码，更新 .env 或 smtp_accounts.json |
| 客户反映没收到邮件 | 大概率进垃圾箱，QQ发的概率更高 |
| 邮件序列发送用 QQ | 在 smtp_accounts.json 里配好 qq1，运行加 `SMTP_ACCOUNT=qq1` |

---

*UniBeauty EDM System · QQ邮箱SMTP补充文档 · 2026年3月*
