# 邮件排版布局 — 自选喜欢的排版

在 `.env` 中设置 `EMAIL_LAYOUT=布局名`，发信时会自动套用对应排版。

---

## 可用布局

| 布局名 | 文件 | 风格 |
|--------|------|------|
| `default` | default.html | 默认，不套用额外布局 |
| `minimal` | minimal.html | 极简：白底黑字，留白多 |
| `card` | card.html | 卡片式：顶部色条 + 圆角内容区 |
| `professional` | professional.html | 专业：左侧竖线 + 衬线字体 |

---

## 使用方式

**1. 在 .env 中设置：**
```bash
EMAIL_LAYOUT=card
```

**2. 运行发信：**
```bash
python run_sequence.py -l 名单.csv
```

同一批邮件会统一使用所选排版。

---

## 自定义布局

在 `layouts/` 下新建 `mylayout.html`，内含 `{{content}}` 占位符：

```html
<table width="100%" cellpadding="0" cellspacing="0">
  <tr><td style="padding: 20px;">{{content}}</td></tr>
</table>
```

然后在 `.env` 设置 `EMAIL_LAYOUT=mylayout` 即可。

---

## 注意事项

- 使用 **inline style**，避免 `<style>` 标签（部分邮箱会过滤）
- 保持宽度约 600px，兼容多数客户端
- Gmail、Foxmail、QQ 邮箱均支持 HTML 排版
