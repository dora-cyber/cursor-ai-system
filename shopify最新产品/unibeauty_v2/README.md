# Unibeauty 邮件自动写作系统 v2

## 文件结构（就这6个文件）

```
unibeauty_email_system/
├── config.py     ← API Key、Gmail账号、发送时间配置
├── brands.py     ← 品牌列表（你主要编辑这个）
├── content.py    ← 内容蓄水池（18个写作角度）
├── db.py         ← 数据库操作（不用动）
├── generate.py   ← 第一步：调API写邮件
├── review.py     ← 第二步：人工审阅确认
└── send.py       ← 第三步：定时发送
```

生成后会多一个文件：
```
└── outreach.db   ← 所有邮件都在这里（自动创建）
```

---

## 第一次跑起来（5分钟）

### 1. 安装依赖
```bash
pip install anthropic
```

### 2. 设置 API Key
去 https://console.anthropic.com 注册，充值 $5，复制 API Key
```bash
export ANTHROPIC_API_KEY=sk-ant-你的key
```

### 3. 设置 Gmail 应用专用密码
- 登录 Google账号 → 安全 → 两步验证（先开启）
- 搜索"应用专用密码" → 选择"邮件" → 生成 → 复制16位密码
```bash
export GMAIL_APP_PASSWORD=xxxx xxxx xxxx xxxx
```

### 4. 在 config.py 里填你的 Gmail 地址
打开 `config.py`，把 `GMAIL_ADDRESS` 改成你的邮箱。

---

## 日常使用流程

### 第一步：加品牌
打开 `brands.py`，在 `BRANDS` 列表里加条目：
```python
{
    "brand_name": "品牌名",
    "country": "AU",
    "route": "strip",      # 从6种路由里选一个
    "contacts": ["email@brand.com"],
    "note": "一句话备注",
},
```

路由类型选择：
| 你的判断 | route 填什么 |
|---------|------------|
| 品牌已有磁吸产品线 | `magnetic` |
| Cluster/DIY品牌 | `cluster` |
| 条装为主，无磁吸 | `strip` |
| 免胶/自粘系列 | `self_adhesive` |
| 分销商/进口商 | `distributor` |
| 国民品牌/零售连锁 | `national` |

### 第二步：生成邮件
```bash
python generate.py
```
所有品牌的 Day1/4/8 三封邮件写好，存入数据库（状态：draft）

### 第三步：审阅邮件
```bash
python review.py
```
终端里逐封显示，你按：
- `Y` 或直接回车 → 放行
- `E` → 编辑后放行
- `S` → 跳过（下次继续审）
- `Q` → 退出

放行后状态变成 pending，等待发送。

### 第四步：发送（每天早上跑一次）
```bash
python send.py
```
自动发送今天该发的邮件，同时检测是否有品牌回复了。
收到回复 → 自动停止该品牌后续邮件。

---

## 常用命令

```bash
# 只生成某一个品牌
python generate.py --brand "Youthphoria"

# 重新生成（覆盖已有）
python generate.py --force

# 只审阅某一个品牌
python review.py --brand "Youthphoria"

# 预览发送，不实际发出
python send.py --dry-run

# 只检测回复，不发邮件
python send.py --check
```

---

## 想改邮件写作方向

打开 `content.py`，找到对应的角度名称，修改里面的描述文字。
改完后对想重新生成的品牌跑：
```bash
python generate.py --brand "品牌名" --force
```

---

## 费用参考

| 规模 | 邮件数 | 大约费用 |
|-----|-------|---------|
| 7个品牌 | 21封 | $0.06 |
| 100个品牌 | 300封 | $0.90 |
| 300个品牌 | 900封 | $2.70 |

$30充值可以跑很多个月。

---

*Unibeauty Supply Chain | doraliu@unibeautycosmetics.com*
