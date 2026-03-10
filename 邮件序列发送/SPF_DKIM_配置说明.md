# SPF 与 DKIM 配置说明 — 保证邮件不进垃圾箱

用 **Google Workspace 企业邮箱** 发信时，域名和 SPF/DKIM 通常已由 Google 托管，只需在管理后台确认即可。

---

## 一、Google Workspace 自带情况

- **SPF**：使用 Google 发信，一般已在域名 DNS 里配置好一条 `v=spf1 include:_spf.google.com ~all`（或 `?all`）。无需自建 SPF。
- **DKIM**：Google 为你的域名提供 DKIM 签名。需在 **Google Admin 控制台** 里为对应域名**启用 DKIM**，并按提示在域名 DNS 添加给出的 CNAME 记录。

只要 SPF + DKIM 都正确，进垃圾箱的概率会明显降低。

---

## 二、在 Google Admin 里检查 / 开启 DKIM

1. 登录 [admin.google.com](https://admin.google.com)（需 Workspace 管理员账号）。
2. 进入 **应用 → Google Workspace → Gmail → 验证电子邮件**（或 **Apps → Google Workspace → Gmail → Authenticate email**）。
3. 找到 **DKIM** 或 **为您的网域生成 DKIM 密钥**：
   - 若未启用：点击 **生成新密钥**，选择 2048 位，复制 Google 给出的 **主机名** 和 **TXT 记录值**。
4. 到你的**域名 DNS 管理**（如 Cloudflare、阿里云、GoDaddy）里，添加一条 **CNAME**（或按 Google 提示的类型）：
   - 主机名：Google 给出的那一串（如 `google._domainkey` 或类似）。
   - 指向/值：Google 给出的目标（如 `google.com.dkim.example.com` 或 TXT 值）。
5. 保存 DNS，等待生效（几分钟到几小时）。回到 Admin 里点击 **开始验证**，状态变为“已生效”即可。

---

## 三、检查 SPF（可选）

在域名 DNS 里查看是否已有 TXT 记录：

- **名称**：`@` 或根域名（如 `yourcompany.com`）。
- **内容** 类似：`v=spf1 include:_spf.google.com ~all`。

若没有，添加一条；若已有其他 SPF（如 `include:...`），在末尾的 `~all` 或 `-all` 前加上 `include:_spf.google.com`，避免多条 SPF 记录冲突（只保留一条 TXT，把多个 include 写在同一条里）。

---

## 四、发信习惯建议（减少进垃圾箱）

- 控制频率：脚本已做**随机延迟 120–300 秒**、**每日上限 100 封**、**同一人间隔 ≥36 小时**，有利于降低被判定为群发的风险。
- 内容：避免大量大写、过多链接、敏感词堆砌；你的模板已是正常商务英文，保持即可。
- 发信邮箱：尽量用**企业域名**（如 `dora@unibeautycosmetics.com`），并在 Gmail/Workspace 里用该地址发信（脚本用默认身份发送即可）。

---

## 五、小结

| 项目       | 做法 |
|------------|------|
| **SPF**    | 域名 DNS 一条 TXT：`v=spf1 include:_spf.google.com ~all`（无则加，有则合并 include）。 |
| **DKIM**   | Admin 控制台为域名生成 DKIM，在 DNS 添加 Google 给出的 CNAME/TXT，并完成验证。 |
| **发信节奏** | 已由脚本限制：延迟、日上限、间隔 36 小时。 |

完成以上后，再用脚本发信，到达率和进收件箱的概率会更好。
