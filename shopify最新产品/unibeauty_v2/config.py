"""
Unibeauty 邮件系统 — 全局配置
修改这里的东西不需要懂代码，按注释填就行
"""

import os

# ══════════════════════════════════════════════
# 你需要填的配置
# ══════════════════════════════════════════════

# Anthropic API Key（去 console.anthropic.com 申请）
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")

# Gmail 发件账号
GMAIL_ADDRESS  = "doraliu@unibeautycosmetics.com"

# Gmail 应用专用密码（去 Google账号 → 安全 → 应用专用密码 生成）
# 不是你的Gmail登录密码，是单独生成的16位密码
GMAIL_APP_PASSWORD = os.environ.get("GMAIL_APP_PASSWORD", "")

# 数据库文件路径（不用改）
DB_PATH = "outreach.db"

# 发送时间间隔（天）
DAY1_OFFSET = 0   # 第一封：立即
DAY4_OFFSET = 4   # 第二封：4天后
DAY8_OFFSET = 8   # 第三封：8天后

# 每天发送窗口（澳洲时间 9-11am = 北京时间 7-9am）
SEND_HOUR_START = 7   # 北京时间
SEND_HOUR_END   = 9

# Claude 模型
MODEL = "claude-sonnet-4-5"
