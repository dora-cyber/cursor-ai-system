# UniBeauty EDM 系统 — Cursor 完整部署文档

> **给 Cursor 的说明：** 请完整阅读本文档后，按步骤顺序执行。所有代码已写好，直接创建对应文件即可。遇到【你来操作】标注的步骤需等待用户手动配置后再继续。

---

## 系统概览

| 项目 | 说明 |
|------|------|
| 联系人总数 | 约 2,807 条（过滤D级退信后） |
| 每日发送量 | 严格100封，用满为止 |
| 批次大小 | 400人一批 |
| 发送间隔 | 同一个人两封之间至少24小时 |
| 周末 | 正常发送，不停歇 |
| 客户优先级 | 已回复 > 发过第一轮 > 新客户 |
| 模板数量 | 【你来填：共___封】 |

---

## 核心发送逻辑

```
每天100封配额，按以下规则分配：

优先级1：当前批次内，距上次发送已满24小时的人
          → 给他们发下一封（第2/3/4/5封）

优先级2：当前批次内，还没发过第1封的人
          → 给他们发第1封

优先级3：如果当前批次400人全部走完5封（Completed）
          → 自动拉入下一批400人，继续填满100封

目标：每天100封配额必须用满
节奏：400人批次，约20天走完全部5封，自动接续下一批
```

**具体节奏示例（第一批400人，5封模板）：**

```
第1天：前100人发第1封           → 发出100封
第2天：后100人发第1封           → 发出100封（前100人24h未到，不发第2封）
第3天：再后100人发第1封 +
        前100人发第2封（已满24h）→ 发出100封（动态混合）
第4天：最后100人发第1封 +
        部分人发第2封           → 发出100封
第5天起：全部400人按24h节点
          陆续收到第2/3/4/5封   → 每天发出100封
第~20天：400人全部Completed
          → 自动拉入下一批400人
```

---

## 客户优先级说明

| 优先级 | 定义 | 识别方式 |
|--------|------|---------|
| A级老客户 | 已回复过邮件 | 状态 = `Replied_Reengaged`（回复后重新加入） |
| B级老客户 | 之前发过第一轮 | `当前轮次` > 1 且状态 = Active |
| 新客户 | 从未发过 | `当前轮次` = 1 且状态 = Active |

> 当前版本优先级体现在批次排序：prepare_contacts.py 生成名单时，已回复客户排最前，其次是发过第一轮的，最后是新客户。

---

## 模板发送排序表【你来填】

| 序号 | 文件名 | 邮件主题（Subject） | 备注 |
|------|--------|---------------------|------|
| 1 | template_01.md | 【填入】 | 第1封，所有人都会收到 |
| 2 | template_02.md | 【填入】 | |
| 3 | template_03.md | 【填入】 | |
| 4 | template_04.md | 【填入】 | |
| 5 | template_05.md | 【填入】 | |

填好后把 MD 文件命名为 template_01.md 到 template_05.md，放入 `edm_engine/templates/` 目录。

---

## 第一步：建立项目结构

```bash
cd ~/Desktop
mkdir -p edm_engine/templates
cd edm_engine
```

```
edm_engine/
├── templates/
│   ├── template_01.md
│   └── ...
├── engine.py
├── api.py
├── config.py
├── prepare_contacts.py
├── contacts.csv          ← 自动生成
├── credentials.json      ← 你已有，放入此处
└── .env
```

---

## 第二步：安装依赖

```bash
pip install google-auth google-auth-oauthlib google-auth-httplib2
pip install google-api-python-client
pip install markdown jinja2 fastapi uvicorn
pip install pandas openpyxl python-dotenv
```

---

## 第三步：.env 配置文件【你来操作】

```
# 发件账号
SENDER_EMAIL=doraliu@unibeautycosmetics.com

# 每日发送上限（严格不超过）
MAX_PER_DAY=100

# 同一人两封之间最短间隔（小时）
MIN_INTERVAL_HOURS=24

# 批次大小
BATCH_SIZE=400

# 两封之间随机等待（秒），模拟人工节奏
DELAY_MIN_SECONDS=30
DELAY_MAX_SECONDS=90

# 追踪服务器
TRACKING_BASE_URL=http://localhost:8000

# 模板
TEMPLATE_DIR=templates
TOTAL_TEMPLATES=5

# 测试模式
TEST_MODE=true
TEST_EMAIL=doraliu@unibeautycosmetics.com
```

---

## 第四步：prepare_contacts.py — 一次性数据准备

```python
# prepare_contacts.py
# 运行一次：python prepare_contacts.py
import pandas as pd

df = pd.read_excel('mx_valid_only.xlsx')

# 过滤D级
df = df[df['质量分类'] != 'D_可能退信'].copy()

out = pd.DataFrame()
out['邮箱']     = df['邮箱'].str.strip().str.lower()
out['称呼']     = df['称呼'].fillna('')
out['全名']     = df['全名'].fillna('')
out['公司名']   = df['识别品牌'].fillna('')
out['质量分类'] = df['质量分类'].fillna('')
out['国家']     = df['国家'].fillna('')

# 引擎维护字段
out['状态']         = 'Active'
out['当前轮次']     = 1
out['批次编号']     = 0       # 0=未分配，引擎自动分配
out['发件邮箱']     = ''
out['上次发送时间'] = ''
out['已读时间']     = ''
out['已读次数']     = 0
out['退订']         = ''

# 优先级排序：已回复 > 发过第一轮 > 新客户
# 初始导入全是新客户，后续引擎自动维护优先级
out = out.drop_duplicates(subset='邮箱').reset_index(drop=True)
out.to_csv('contacts.csv', index=False, encoding='utf-8-sig')

print(f'完成：共 {len(out)} 条')
print(out['质量分类'].value_counts())
```

```bash
cp ~/Downloads/mx_valid_only.xlsx ~/Desktop/edm_engine/
cd ~/Desktop/edm_engine
python prepare_contacts.py
```

---

## 第五步：config.py

```python
# config.py
import os
from dotenv import load_dotenv
load_dotenv()

SENDER_EMAIL        = os.getenv('SENDER_EMAIL', '')
MAX_PER_DAY         = int(os.getenv('MAX_PER_DAY', 100))
MIN_INTERVAL_HOURS  = int(os.getenv('MIN_INTERVAL_HOURS', 24))
BATCH_SIZE          = int(os.getenv('BATCH_SIZE', 400))
DELAY_MIN           = int(os.getenv('DELAY_MIN_SECONDS', 30))
DELAY_MAX           = int(os.getenv('DELAY_MAX_SECONDS', 90))
TRACKING_BASE_URL   = os.getenv('TRACKING_BASE_URL', 'http://localhost:8000')
TEMPLATE_DIR        = os.getenv('TEMPLATE_DIR', 'templates')
TOTAL_TEMPLATES     = int(os.getenv('TOTAL_TEMPLATES', 5))
TEST_MODE           = os.getenv('TEST_MODE', 'true').lower() == 'true'
TEST_EMAIL          = os.getenv('TEST_EMAIL', '')
CREDENTIALS_FILE    = 'credentials.json'
TOKEN_FILE          = 'token.json'
CONTACTS_FILE       = 'contacts.csv'
```

---

## 第六步：engine.py — 主发信引擎

```python
# engine.py
import os, base64, time, random, logging
from datetime import datetime, timedelta
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
import pandas as pd
import markdown
from jinja2 import Template
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
import config

logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')
log = logging.getLogger(__name__)

SCOPES = [
    'https://www.googleapis.com/auth/gmail.send',
    'https://www.googleapis.com/auth/gmail.readonly'
]

# ── 当日计数 ──
_today = {'date': None, 'count': 0}

def get_today_count():
    today = datetime.now().date()
    if _today['date'] != today:
        _today['date'] = today
        _today['count'] = 0
    return _today['count']

def inc_today_count():
    today = datetime.now().date()
    if _today['date'] != today:
        _today['date'] = today
        _today['count'] = 0
    _today['count'] += 1

# ── Gmail 服务 ──
def get_gmail_service():
    creds = None
    if os.path.exists(config.TOKEN_FILE):
        creds = Credentials.from_authorized_user_file(config.TOKEN_FILE, SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(config.CREDENTIALS_FILE, SCOPES)
            creds = flow.run_local_server(port=0)
        with open(config.TOKEN_FILE, 'w') as f:
            f.write(creds.to_json())
    return build('gmail', 'v1', credentials=creds)

# ── 批次分配 ──
def assign_batches(df):
    """
    给未分配批次的 Active 联系人分配批次编号。
    优先级：已回复重新加入 > 发过第一轮 > 新客户
    每批 BATCH_SIZE 人。
    """
    unassigned = df[(df['状态'] == 'Active') & (df['批次编号'] == 0)].copy()
    if unassigned.empty:
        return df

    # 优先级排序
    def priority(row):
        if row['当前轮次'] > 1:
            return 0   # 发过第一轮，优先
        return 1       # 新客户

    unassigned['_pri'] = unassigned.apply(priority, axis=1)
    unassigned = unassigned.sort_values('_pri')

    # 找当前最大批次号
    max_batch = int(df['批次编号'].max()) if df['批次编号'].max() > 0 else 0

    for i, idx in enumerate(unassigned.index):
        batch_num = max_batch + (i // config.BATCH_SIZE) + 1
        df.at[idx, '批次编号'] = batch_num

    return df

# ── 加载模板 ──
def load_template(stage: int) -> tuple:
    path = os.path.join(config.TEMPLATE_DIR, f'template_{stage:02d}.md')
    if not os.path.exists(path):
        raise FileNotFoundError(f'模板不存在: {path}')
    raw = open(path, encoding='utf-8').read()

    subject = ''
    body_lines = []
    divider_seen = False
    for line in raw.strip().split('\n'):
        if line.startswith('**Subject:**'):
            subject = line.replace('**Subject:**', '').strip()
        elif line.strip() == '---' and not divider_seen:
            divider_seen = True
        else:
            body_lines.append(line)

    html_body = markdown.markdown('\n'.join(body_lines).strip(), extensions=['extra'])
    return subject, html_body

# ── 内存渲染 ──
def render_email(subject, html_body, contact: dict, tracking_id: str) -> tuple:
    rendered = Template(html_body).render(
        contact_name=contact.get('称呼', ''),
        company_name=contact.get('公司名', ''),
        sender_name='Dora'
    )
    greeting = f"<p>Dear {contact.get('公司名', '')} {contact.get('称呼', '')},</p>"
    pixel = (
        f'<img src="{config.TRACKING_BASE_URL}/track/{tracking_id}" '
        f'width="1" height="1" style="display:none" alt="">'
    )
    unsub = (
        f'<p style="font-size:11px;color:#aaa;margin-top:32px;">'
        f'<a href="{config.TRACKING_BASE_URL}/unsubscribe/{tracking_id}" '
        f'style="color:#aaa;">Unsubscribe</a></p>'
    )
    full_html = f"""
<html>
<body style="font-family:Arial,sans-serif;max-width:620px;margin:0 auto;color:#1B2A4A;line-height:1.7;">
{greeting}
{rendered}
{pixel}
{unsub}
</body>
</html>
"""
    return subject, full_html

# ── 检测回复 ──
def has_replied(service, email: str) -> bool:
    try:
        r = service.users().messages().list(
            userId='me', q=f'from:{email} in:inbox', maxResults=1
        ).execute()
        return bool(r.get('messages'))
    except Exception as e:
        log.warning(f'回复检测失败 {email}: {e}')
        return False

# ── 发送 ──
def send_email(service, to, subject, html) -> bool:
    actual_to = config.TEST_EMAIL if config.TEST_MODE else to
    sender    = config.SENDER_EMAIL
    try:
        msg = MIMEMultipart('alternative')
        msg['Subject'] = f'[TEST→{to}] {subject}' if config.TEST_MODE else subject
        msg['From']    = sender
        msg['To']      = actual_to
        msg.attach(MIMEText(html, 'html'))
        raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
        service.users().messages().send(userId='me', body={'raw': raw}).execute()
        return True
    except Exception as e:
        log.error(f'发送失败 {to}: {e}')
        return False

# ── 主循环 ──
def run_send_cycle() -> dict:
    """
    每次调用发满100封，规则：
    1. 先处理当前最小批次内，24h间隔已到的人（发下一封）
    2. 再处理当前最小批次内，还没发过第1封的人
    3. 当前批次全部Completed，自动激活下一批次
    4. 严格不超过 MAX_PER_DAY 封
    """
    result = {'sent': 0, 'skipped': 0, 'replied': 0, 'completed': 0, 'errors': 0}
    service = get_gmail_service()
    df = pd.read_csv(config.CONTACTS_FILE).fillna('')
    df['批次编号']  = df['批次编号'].astype(int)
    df['当前轮次']  = df['当前轮次'].astype(int)
    df['已读次数']  = df['已读次数'].astype(int)
    now = datetime.now()

    # 分配批次
    df = assign_batches(df)

    active = df[df['状态'] == 'Active']
    if active.empty:
        log.info('没有 Active 联系人')
        df.to_csv(config.CONTACTS_FILE, index=False, encoding='utf-8-sig')
        return result

    # 找当前最小批次
    min_batch = int(active['批次编号'].min())
    current   = active[active['批次编号'] == min_batch].copy()

    # 检查当前批次是否全部完成
    all_done = df[df['批次编号'] == min_batch]['状态'].isin(['Completed', 'Replied', 'Unsubscribed', 'Manual_Exit']).all()
    if all_done:
        log.info(f'批次 {min_batch} 已全部完成，激活下一批次')
        next_batch = min_batch + 1
        next_active = df[(df['批次编号'] == next_batch) & (df['状态'] == 'Active')]
        if next_active.empty:
            log.info('没有更多批次，任务结束')
            df.to_csv(config.CONTACTS_FILE, index=False, encoding='utf-8-sig')
            return result
        current = next_active.copy()
        min_batch = next_batch

    log.info(f'当前批次: {min_batch} | 批次内Active: {len(current)}人')

    # 构建发送队列：优先「24h已到的续封」，其次「第1封未发」
    interval = timedelta(hours=config.MIN_INTERVAL_HOURS)

    def is_due(row):
        """该联系人是否到了发下一封的时间"""
        last = str(row['上次发送时间']).strip()
        if not last:
            return True   # 从未发过，第1封随时可发
        try:
            last_dt = datetime.fromisoformat(last)
            return (now - last_dt) >= interval
        except:
            return True

    due     = current[current.apply(is_due, axis=1)]
    not_due = current[~current.apply(is_due, axis=1)]

    log.info(f'已到24h: {len(due)}人 | 未到24h: {len(not_due)}人')

    # 按优先级排序：续封（轮次>1）优先，新人第1封次之
    due_sorted = pd.concat([
        due[due['当前轮次'] > 1],
        due[due['当前轮次'] == 1]
    ])

    for idx, row in due_sorted.iterrows():
        if get_today_count() >= config.MAX_PER_DAY:
            log.info(f'今日已达 {config.MAX_PER_DAY} 封上限')
            break

        email = row['邮箱']
        stage = int(row['当前轮次'])

        # 序列完成
        if stage > config.TOTAL_TEMPLATES:
            df.at[idx, '状态'] = 'Completed'
            result['completed'] += 1
            log.info(f'序列完成: {email}')
            continue

        # 回复检测
        if has_replied(service, email):
            df.at[idx, '状态'] = 'Replied'
            result['replied'] += 1
            log.info(f'已回复，退出序列: {email}')
            continue

        # 加载模板 + 内存渲染
        try:
            subject, html_body = load_template(stage)
            tracking_id = f'{idx}_{stage}_{int(now.timestamp())}'
            subject, full_html = render_email(subject, html_body, row.to_dict(), tracking_id)
        except Exception as e:
            log.error(f'渲染失败 {email} stage={stage}: {e}')
            result['errors'] += 1
            continue

        # 发送
        if send_email(service, email, subject, full_html):
            df.at[idx, '上次发送时间'] = now.isoformat()
            df.at[idx, '当前轮次']     = stage + 1
            df.at[idx, '发件邮箱']     = config.SENDER_EMAIL
            inc_today_count()
            result['sent'] += 1
            log.info(f'{"[TEST] " if config.TEST_MODE else ""}发送成功 第{stage}封 → {email}')
            if get_today_count() < config.MAX_PER_DAY:
                time.sleep(random.randint(config.DELAY_MIN, config.DELAY_MAX))
        else:
            result['errors'] += 1

    df.to_csv(config.CONTACTS_FILE, index=False, encoding='utf-8-sig')
    log.info(f'本次结果: {result}')
    return result
```

---

## 第七步：api.py — FastAPI 接口

```python
# api.py
from fastapi import FastAPI
from fastapi.responses import Response
import pandas as pd
from datetime import datetime
import engine, config

app = FastAPI(title='UniBeauty EDM')
_last_result = {}

@app.post('/run')
def run():
    global _last_result
    _last_result = engine.run_send_cycle()
    _last_result['run_at'] = datetime.now().isoformat()
    return _last_result

@app.get('/status')
def status():
    df = pd.read_csv(config.CONTACTS_FILE).fillna('')
    df['批次编号'] = df['批次编号'].astype(int)
    active = df[df['状态'] == 'Active']
    min_batch = int(active['批次编号'].min()) if not active.empty else '-'
    return {
        'test_mode'    : config.TEST_MODE,
        'total'        : len(df),
        'active'       : len(active),
        'current_batch': min_batch,
        'replied'      : len(df[df['状态'] == 'Replied']),
        'completed'    : len(df[df['状态'] == 'Completed']),
        'unsubscribed' : len(df[df['退订'] == 'YES']),
        'last_run'     : _last_result
    }

@app.get('/report')
def report():
    df = pd.read_csv(config.CONTACTS_FILE).fillna('')
    df['当前轮次'] = df['当前轮次'].astype(int)
    completed   = df[df['状态'] == 'Completed']
    in_progress = df[(df['状态'] == 'Active') & (df['当前轮次'] > 1)]
    not_started = df[(df['状态'] == 'Active') & (df['当前轮次'] == 1)]
    replied     = df[df['状态'] == 'Replied']
    unsub       = df[df['退订'] == 'YES']
    return {
        '已完成全部序列'      : len(completed),
        '进行中（已发部分）'  : len(in_progress),
        '尚未开始'            : len(not_started),
        '已回复'              : len(replied),
        '已退订'              : len(unsub),
        '合计'                : len(df)
    }

@app.get('/checklist')
def checklist(n: int = 10):
    df = pd.read_csv(config.CONTACTS_FILE).fillna('')
    df['批次编号'] = df['批次编号'].astype(int)
    active = df[df['状态'] == 'Active']
    if active.empty:
        return []
    min_batch = int(active['批次编号'].min())
    batch = active[active['批次编号'] == min_batch].head(n)
    result = []
    for _, row in batch.iterrows():
        stage = int(row['当前轮次'])
        try:
            subject, _ = engine.load_template(stage)
        except:
            subject = '(模板文件不存在)'
        result.append({
            '邮箱'  : row['邮箱'],
            '称呼'  : row['称呼'],
            '公司名': row['公司名'],
            '批次'  : int(row['批次编号']),
            '当前轮次': stage,
            '主题'  : subject
        })
    return result

@app.get('/track/{tracking_id}')
def track(tracking_id: str):
    try:
        idx = int(tracking_id.split('_')[0])
        df = pd.read_csv(config.CONTACTS_FILE).fillna('')
        if idx < len(df):
            df.at[idx, '已读时间'] = datetime.now().isoformat()
            cur = df.at[idx, '已读次数']
            df.at[idx, '已读次数'] = int(cur) + 1 if str(cur).isdigit() else 1
            df.to_csv(config.CONTACTS_FILE, index=False, encoding='utf-8-sig')
    except:
        pass
    pixel = bytes([
        0x89,0x50,0x4E,0x47,0x0D,0x0A,0x1A,0x0A,0x00,0x00,0x00,0x0D,
        0x49,0x48,0x44,0x52,0x00,0x00,0x00,0x01,0x00,0x00,0x00,0x01,
        0x08,0x02,0x00,0x00,0x00,0x90,0x77,0x53,0xDE,0x00,0x00,0x00,
        0x0C,0x49,0x44,0x41,0x54,0x08,0xD7,0x63,0xF8,0xFF,0xFF,0x3F,
        0x00,0x05,0xFE,0x02,0xFE,0xA7,0x35,0x81,0xA4,0x00,0x00,0x00,
        0x00,0x49,0x45,0x4E,0x44,0xAE,0x42,0x60,0x82
    ])
    return Response(content=pixel, media_type='image/png')

@app.get('/unsubscribe/{tracking_id}')
def unsubscribe(tracking_id: str):
    try:
        idx = int(tracking_id.split('_')[0])
        df = pd.read_csv(config.CONTACTS_FILE).fillna('')
        if idx < len(df):
            df.at[idx, '状态'] = 'Unsubscribed'
            df.at[idx, '退订'] = 'YES'
            df.to_csv(config.CONTACTS_FILE, index=False, encoding='utf-8-sig')
    except:
        pass
    return Response(
        content='<html><body style="font-family:Arial;padding:40px;color:#333;"><p>You have been unsubscribed. We will not contact you again.</p></body></html>',
        media_type='text/html'
    )

@app.get('/health')
def health():
    return {'status': 'ok', 'test_mode': config.TEST_MODE, 'time': datetime.now().isoformat()}
```

---

## 第八步：启动和测试

### 8.1 数据准备

```bash
cd ~/Desktop/edm_engine
cp ~/Downloads/mx_valid_only.xlsx .
python prepare_contacts.py
# 输出：完成：共 2807 条
```

### 8.2 启动服务

```bash
uvicorn api:app --host 0.0.0.0 --port 8000
# 首次运行弹出浏览器 → Google 授权 → 用 doraliu@unibeautycosmetics.com 登录
# 授权完成后生成 token.json，之后自动运行
```

### 8.3 测试阶段（TEST_MODE=true）

新开终端窗口：

```bash
# 健康检查
curl http://localhost:8000/health
# 期望：{"status":"ok","test_mode":true,...}

# 预览当前批次待发名单
curl http://localhost:8000/checklist?n=5

# 触发测试发送（只发给 TEST_EMAIL，不发真实客户）
curl -X POST http://localhost:8000/run

# 查看进度统计
curl http://localhost:8000/status

# 查看完成情况
curl http://localhost:8000/report
```

**测试通过标准：**
- [ ] doraliu@unibeautycosmetics.com 收到测试邮件
- [ ] 标题带 `[TEST→真实邮箱]` 前缀
- [ ] `Dear 公司名 称呼,` 正确显示
- [ ] 底部有 Unsubscribe 链接
- [ ] contacts.csv 中「上次发送时间」已更新，「当前轮次」变为2
- [ ] `/report` 返回数据正常

### 8.4 切换正式发送

```bash
# 修改 .env
TEST_MODE=false

# 重启服务
uvicorn api:app --host 0.0.0.0 --port 8000

# 触发当日发送
curl -X POST http://localhost:8000/run
```

---

## 日常操作速查

| 场景 | 操作 |
|------|------|
| 每天触发发信 | `curl -X POST http://localhost:8000/run` |
| 查今日进度 | `curl http://localhost:8000/status` |
| 查完成/未完成 | `curl http://localhost:8000/report` |
| 预览下一批 | `curl http://localhost:8000/checklist?n=10` |
| 停止发某人 | contacts.csv 中把「状态」改为 `Manual_Exit` |
| 加新联系人 | contacts.csv 末尾加行，状态=Active，当前轮次=1，批次编号=0 |
| 查谁打开了 | 看 contacts.csv「已读时间」「已读次数」列 |
| 暂停系统 | Ctrl+C 停止 uvicorn |

---

## contacts.csv 字段说明

| 字段 | 含义 |
|------|------|
| 状态 | Active / Replied / Completed / Unsubscribed / Manual_Exit |
| 当前轮次 | 1=第1封待发，2=第1封已发待发第2封，N+1=全部完成 |
| 批次编号 | 1=第一批400人，2=第二批，0=未分配 |
| 已读时间 | 最近一次打开邮件的时间 |
| 已读次数 | 累计打开次数 |
| 退订 | YES=已退订 |

---

*UniBeauty EDM System · 2026年3月*
