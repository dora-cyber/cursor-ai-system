# 邮箱验证系统 — 独立模块

本模块提供两类能力：**1. 邮箱验证** 和 **2. 目标客户信息收集**。

---

## 目录结构

```
邮箱验证系统/
├── 输入/                      # 放入待处理文件
├── 输出/                      # 验证结果、占位符 CSV
├── mx_verify.py              # 1. 邮箱验证
├── collect_target_customers.py   # 2. 目标客户信息收集
├── prepare_contacts_for_edm.py   # 占位符生成（单邮箱格式，可选）
├── 目标客户收集_标准格式.csv     # 客户收集表模板
├── README.md
└── requirements.txt
```

---

## 1. 邮箱验证

对联系人列表中的邮箱进行 **MX 域名验证**，排除无效、个人、临时邮箱。

```bash
cd 邮箱验证系统

# 将 CSV/Excel 放入 输入/，运行验证
python mx_verify.py

# 或指定文件
python mx_verify.py 输入/你的联系人.csv
```

**输出**：
- `输出/mx_verify_result.xlsx` — 完整验证结果
- `输出/mx_valid_only.xlsx` — 仅有效邮箱

---

## 2. 目标客户信息收集

读取目标客户表（支持**个人邮箱 + 公司邮箱**双列），按优先级验证并选出最终发送邮箱。

**优先规则**：公司邮箱 > 个人邮箱（公司无效时用个人备选）

```bash
cd 邮箱验证系统

# 使用模板
python collect_target_customers.py

# 指定客户表
python collect_target_customers.py 输入/目标客户.csv

# 输出到指定路径
python collect_target_customers.py 输入/目标客户.csv -o 输出/目标联系人_占位符.csv
```

**输入格式**（见 `目标客户收集_标准格式.csv`）：

| 列名 | 说明 |
|------|------|
| 公司邮箱 | 优先使用 |
| 个人邮箱 | 备选 |
| 联系人 | 称呼 |
| 公司名 | 公司全称 |
| 品牌 | 识别品牌 |
| 国家 | AU / NZ |

**输出**：`输出/目标联系人_占位符.csv` — 供 合并待发.py、群发使用

---

## 与后续流程衔接

```
邮箱验证系统/输出/目标联系人_占位符.csv
    → 合并待发.py（+ 2_写作生成/输出/邮件_*.md）
    → 3_邮件群发/输入/待发邮件.csv
    → import_emails.py → 群发
```

---

## 依赖

```bash
pip install dnspython pandas openpyxl
```

或使用 `requirements.txt`：`pip install -r requirements.txt`
