# HTML 邮件模板 — 设计风格说明

可以用 Cursor 把信件写成 HTML，发信时走 HTML 源码，得到有设计风格的邮件，而不是纯文本。

**自选排版**：在 `.env` 设置 `EMAIL_LAYOUT=minimal` 或 `card` 或 `professional`，可选用不同整体排版，见 **layouts/README.md**。

---

## 一、两种模板格式

| 格式 | 扩展名 | 说明 |
|------|--------|------|
| **Markdown** | `*_v2.md` | 正文用 Markdown（`**粗体**`、列表等），脚本自动转 HTML |
| **HTML** | `*_v2.html` | 正文直接写 HTML，脚本透传，保留完整样式 |

同一编号下，如既有 `02_xxx_v2.md` 又有 `02_xxx_v2.html`，优先使用 `.html`。

---

## 二、HTML 模板写法

### 1. 文件结构（与 .md 相同）

```
Subject: 邮件主题
---
<div style="...">
  <p>正文 HTML</p>
</div>
```

第一行 `Subject:` 提取主题，`---` 后的内容为正文，直接作为 HTML 使用。

### 2. 设计示例

```html
Subject: Your bestseller shouldn't drift
---
<div style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto; color: #333; line-height: 1.6;">
  <p style="margin-bottom: 16px;">If you're running lashes on Amazon...</p>
  <div style="background: #f5f5f5; padding: 16px; border-radius: 8px; margin: 16px 0;">
    <strong>What we control batch-to-batch:</strong>
    <ul style="margin: 8px 0 0 16px;">
      <li>Curl retention</li>
      <li>Band texture</li>
    </ul>
  </div>
  <p>We're based in the <strong>Pingdu / Qingdao cluster</strong>...</p>
</div>
```

### 3. 占位符

HTML 中同样支持 `{{contact_name}}`、`{{company_name}}` 等，脚本会在发信前替换。

---

## 三、邮件客户端兼容

- 使用 **inline style**，避免依赖 `<style>`（部分客户端会过滤）
- 图片用 `style="max-width: 100%;"`，脚本会自动补全
- 避免过复杂布局，保持 600px 内宽，多数客户端兼容更好

---

## 四、与 Cursor 配合

1. 在 Cursor 中新建或编辑 `睫毛邮件/v2/02_xxx_v2.html`
2. 让 Cursor 按你的要求写出完整 HTML 信件（颜色、区块、按钮等）
3. 运行 `run_sequence.py` 发信时，脚本会自动识别 HTML 并作为 HTML 源码发送
