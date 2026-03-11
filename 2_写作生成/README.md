# 2_写作生成

写作、排版、内容、输出格式的唯一入口。

## 脚本

| 脚本 | 职能 |
|------|------|
| `content.py` | 语气、结构、角度库、路由表 |
| `generate_sequence.py` | 序列模板 Day1/4/8；`--from-json` 按品牌 |
| `custom_generate.py` | 单封/批量按思路；无参数时扫描 `输入/思路/` |
| `validate_email_format.py` | 输出前格式过筛 |

## 配置

- 复制 `.env.example` 为 `.env`，填入 `ANTHROPIC_API_KEY`
- `.env` 已加入 .gitignore

## 输入 / 输出

- 输入：思路文本；或 `输入/思路.txt`；或 `输入/思路/*.txt`（批量）
- 输出：`输出/邮件_*.md`

## 云端追踪链接（固定）

- 报表：`http://66.42.63.99:8765/report`
- 导出打开：`http://66.42.63.99:8765/export_opened`
- 导出点击：`http://66.42.63.99:8765/export_clicks`
- 手动同步：`python sync_tracking_to_vps.py --base-url "http://66.42.63.99:8765" --secret "ub_sync_2026_xxx"`

## 用法

```bash
cd 2_写作生成

# 单封（命令行给思路）
python custom_generate.py "强调软磁吸专利优势"

# 单封（从 输入/思路.txt 读）
python custom_generate.py

# 批量（处理 输入/思路/ 下所有 .txt）
# 无参数且无 思路.txt 时自动进入
python custom_generate.py

# 序列模板
python generate_sequence.py
python generate_sequence.py --route cluster --market NZ
python generate_sequence.py --from-json ../4.邮箱验证系统/输出/brands_edm.json
```

---

*改完本模块脚本后，再更新本 README。*
