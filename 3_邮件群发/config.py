"""3_邮件群发 — 配置"""
import os
from pathlib import Path

def _load_dotenv():
    p = Path(__file__).resolve().parent / ".env"
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                k, v = k.strip(), v.strip().strip("'\"")
                if k and v and k not in os.environ:
                    os.environ[k] = v
_load_dotenv()

GMAIL_ADDRESS = os.environ.get("GMAIL_ADDRESS", "doraliu@unibeautycosmetics.com")
GMAIL_APP_PASSWORD = os.environ.get("GMAIL_APP_PASSWORD", "")

# 若未配置 App Password，尝试复用「邮件序列发送」的 Gmail API OAuth 授权
SCRIPT_DIR = Path(__file__).resolve().parent
EMAIL_SEQ_DIR = SCRIPT_DIR.parent / "邮件序列发送"
GMAIL_API_CREDENTIALS = os.environ.get("GOOGLE_CREDENTIALS_JSON") or (
    str(EMAIL_SEQ_DIR / "credentials.02.json") if (EMAIL_SEQ_DIR / "credentials.02.json").exists() else ""
)
GMAIL_API_TOKEN = os.environ.get("TOKEN_PATH") or (
    str(EMAIL_SEQ_DIR / "token.json") if (EMAIL_SEQ_DIR / "token.json").exists() else ""
)

# 复用 邮件序列发送 的 SMTP 多账号（Foxmail/QQ 等）
SMTP_ACCOUNTS_JSON = str(EMAIL_SEQ_DIR / "smtp_accounts.json") if (EMAIL_SEQ_DIR / "smtp_accounts.json").exists() else ""
SMTP_ACCOUNT = os.environ.get("SMTP_ACCOUNT", "")  # 指定用哪个 key，如 foxmail1；不填则用第一个

DB_PATH = str(Path(__file__).resolve().parent / "outreach.db")
TRACKING_BASE_URL = os.environ.get("TRACKING_BASE_URL", "")

# 每发件邮箱每天上限（防域名受损），默认 100
DAILY_SEND_LIMIT = int(os.environ.get("DAILY_SEND_LIMIT", "100"))
TRACKING_STORE = os.environ.get("TRACKING_STORE", str(Path(__file__).resolve().parent / ".tracking_store.json"))
