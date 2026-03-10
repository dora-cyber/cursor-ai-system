# 1. 邮件检测 — 独立模块

**作用**：验证邮箱有效性，筛掉无效地址，输出可发信名单。

## 输入

- `输入/` 文件夹：放入联系人 CSV 或 Excel（需含「邮箱」列）

## 输出

- `输出/` 文件夹：`mx_verify_result.xlsx`、`mx_valid_only.xlsx`、`目标联系人_占位符.csv`

## 使用

```bash
cd 1_邮件检测

# 1. 把联系人 CSV 放进 输入/ 文件夹（仅处理第一个文件）

# 2. MX 验证
python mx_verify.py

# 3. 生成占位符
python prepare_contacts.py --no-verify
```

## 依赖

```bash
pip install dnspython pandas openpyxl
```
