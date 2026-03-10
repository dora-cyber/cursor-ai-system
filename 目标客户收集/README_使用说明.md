# 目标客户收集 — 使用说明

## 流程概览

```
目标客户收集表（个人+公司邮箱） 
    → process_target_customers.py（域名验证 + 优先选择）
    → 1_邮件检测/输出/目标联系人_占位符.csv
    → 合并待发.py（+ 2_写作生成/输出/邮件_*.md）
    → 3_邮件群发/输入/待发邮件.csv
    → import_emails.py → 群发
```

## 一、填写目标客户收集表

### 模板位置
`目标客户收集_标准格式.csv`

### 列说明

| 列名 | 说明 | 优先性 |
|------|------|--------|
| **公司邮箱** | 客户工作邮箱（@公司域名） | **优先**：验证通过则使用 |
| **个人邮箱** | 客户个人邮箱（gmail、outlook 等） | **备选**：公司无效时使用 |
| 联系人 | 称呼/姓名 | 占位符 {{称呼}} 用 |
| 公司名 | 公司全称 | 占位符用 |
| 品牌 | 识别品牌 | 占位符用 |
| 国家 | AU / NZ | 市场判断 |
| 备注 | 可选 | - |

### 填写规则
- 公司邮箱和 personal 至少填一个
- **公司邮箱优先**：脚本会先验证公司域名，有效则选用
- 公司无效时自动尝试个人邮箱
- 两个都无效则跳过该行

## 二、运行处理脚本

```bash
cd 目标客户收集

# 使用默认模板
python process_target_customers.py

# 指定你的客户表
python process_target_customers.py 你的客户表.csv

# 输出到指定路径
python process_target_customers.py 客户表.csv -o ../1_邮件检测/输出/目标联系人_占位符.csv

# 不允许个人邮箱备选（仅公司邮箱）
python process_target_customers.py 客户表.csv --skip-personal

# 快速测试（跳过 MX 验证）
python process_target_customers.py 客户表.csv --no-verify
```

## 三、与写作系统、群发衔接

1. **写作生成**（2_写作生成）：按思路生成邮件内容到 `输出/邮件_*.md`
2. **合并待发**：
   ```bash
   cd /Users/dora/Desktop/cursor——ai系统构建
   python 合并待发.py
   ```
   自动读取 `目标联系人_占位符.csv` + 最新 `邮件_*.md` → 生成 `3_邮件群发/输入/待发邮件.csv`
3. **导入并群发**：
   ```bash
   cd 3_邮件群发
   python import_emails.py
   python review.py   # 审阅
   python send.py     # 发送
   ```

## 四、域名有效性验证

- 使用 DNS MX 记录验证，与 `1_邮件检测/mx_verify.py` 相同逻辑
- 格式检查：符合 RFC 邮箱格式
- 排除：临时邮箱（tempmail、10minutemail 等）
- 公司优先时，个人域名（gmail 等）仅在 `--skip-personal` 未设置时作为备选
