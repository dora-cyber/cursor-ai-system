# 给 Claude Code 的指令：优化邮件文案 + Lusha Engage 占位符

把下面整段复制到 Claude Code（终端里 `claude` 或 `claude -p "..."`）即可。

---

## 复制从这里开始 ▼

```
我的目标是优化现有的 B2B 假睫毛/睫毛供应链英文邮件文案，并用于 Lusha Engage 群发。

请你做两件事：

1. **优化邮件写作**  
   在保留现有核心卖点（高端供应链、一站式平度产业集群、稳定复购、包装合规、ERP 追溯等）的前提下，优化措辞、段落结构和可读性，让邮件更专业、简洁、易读。语气保持 B2B、专业、不啰嗦。

2. **使用与 Lusha Engage 一致的占位符**  
   - 在邮件**开头**必须有一句称呼，格式为：**Dear {{first_name}},**
   （若 Lusha 里用的是 contact 全名或其它字段，请同时给一版 **Dear {{contact_name}},**
   方便我按 Lusha 后台实际字段名替换。）
   - 正文中如需要提到对方公司，用 **{{company_name}}** 作为占位符，发信时由 Lusha 自动替换。
   - 不要发明 Lusha 里没有的占位符；若不确定，只使用最常见的：{{first_name}}、{{last_name}}、{{company_name}}、{{contact_name}}。

请直接输出优化后的邮件正文（含 Subject 行），并在开头保留：
Subject: ...
---
Dear {{first_name}},

（然后接正文、结尾落款和联系方式。）

若可以，再给一版**纯文本**和一版**简单 HTML**（只含 <p> 换行、<strong> 加粗），方便我分别贴进 Lusha 的纯文本或 HTML 模板。
```

---

## 复制到这里结束 ▲

---

## 使用方式

- **单次优化当前邮件**：在终端执行  
  `claude -p "（把上面「复制从这里开始」到「复制到这里结束」之间的整段内容粘贴到这里）"`

- **让 Claude 读你本地邮件再优化**：先  
  `claude`  
  进入交互后输入：  
  “请先读我当前目录下的 `01_高端睫毛供应链-更快上新更稳复购_EN.md`，再按我下面这段要求优化邮件并加上 Lusha 占位符。”  
  然后粘贴上面「复制从这里开始」到「复制到这里结束」之间的整段。

---

## 占位符与 Lusha Engage 的对应

| 本指令里的占位符   | Lusha Engage 常见字段（以实际后台为准） |
|--------------------|----------------------------------------|
| `{{first_name}}`   | 名 / First name                        |
| `{{last_name}}`    | 姓 / Last name                         |
| `{{contact_name}}` | 全名 / Full name                       |
| `{{company_name}}` | 公司名 / Company name                  |

若 Lusha 后台的合并字段写法不同（例如 `{first_name}` 或 `{{firstName}}`），把输出里的占位符批量替换成后台显示的写法即可。

---

## 与本脚本（run_sequence.py）的占位符一致说明

本仓库的 **run_sequence.py** 发信时会替换以下占位符（与上表一致，便于模板通用）：

| 占位符 | 来源 |
|--------|------|
| `{{first_name}}` | CSV 的 first_name/名 列；若无则从 contact_name 取第一个词 |
| `{{last_name}}` | CSV 的 last_name/姓 列；若无则从 contact_name 取其余部分 |
| `{{contact_name}}` | CSV 的 客户名/联系人/contact_name 列 |
| `{{company_name}}` | CSV 的 公司名/company 列 |

- 模板中称呼建议：**Dear {{first_name}},**
- 正文中提及对方公司用 **{{company_name}}**。
- 脚本发信前会把上述占位符全部替换为 leads 中的实际值，不会原样发出；若 CSV 无 first_name 列，会用联系人名的首词作为 first_name。
