"""3_邮件群发 — 数据库"""
import sqlite3
from config import DB_PATH

def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def _migrate(conn):
    cur = conn.execute("PRAGMA table_info(emails)")
    cols = {row[1] for row in cur.fetchall()}
    if "contact_name" not in cols:
        conn.execute("ALTER TABLE emails ADD COLUMN contact_name TEXT")
    if "company_name" not in cols:
        conn.execute("ALTER TABLE emails ADD COLUMN company_name TEXT")
    cur = conn.execute("PRAGMA table_info(send_log)")
    slog_cols = {row[1] for row in cur.fetchall()}
    if "from_addr" not in slog_cols:
        conn.execute("ALTER TABLE send_log ADD COLUMN from_addr TEXT")
    conn.commit()

def init_db():
    conn = get_conn()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS emails (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            brand_name TEXT NOT NULL,
            contact_email TEXT NOT NULL,
            contact_name TEXT,
            company_name TEXT,
            sequence_day INTEGER NOT NULL DEFAULT 1,
            scheduled_date TEXT,
            subject TEXT,
            body TEXT,
            angle_key TEXT,
            route TEXT,
            status TEXT DEFAULT 'draft',
            sent_at TEXT,
            replied_at TEXT,
            created_at TEXT DEFAULT (datetime('now'))
        );
        CREATE TABLE IF NOT EXISTS send_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email_id INTEGER,
            action TEXT,
            note TEXT,
            created_at TEXT DEFAULT (datetime('now'))
        );
    """)
    conn.commit()
    _migrate(conn)
    return conn

def save_email(conn, brand_name, contact_email, day, scheduled_date, subject, body, angle_key="custom", route="custom", contact_name=None, company_name=None):
    conn.execute("""
        INSERT INTO emails (brand_name, contact_email, contact_name, company_name, sequence_day, scheduled_date, subject, body, angle_key, route, status)
        VALUES (?,?,?,?,?,?,?,?,?,?,'draft')
    """, (brand_name, contact_email, contact_name, company_name, day, scheduled_date, subject, body, angle_key, route))
    conn.commit()

def get_pending_emails(conn, today_str):
    """
    序列邮件：每人每天最多一封。
    同一联系人有多封待发时，只取 sequence_day 最小（其次 id 最小）的一封。
    优先级：已进入序列的联系人（已收过我们信的）优先，让他们先收齐；新联系人拉长周期后发。

    兼容旧数据：scheduled_date 为 NULL 时也纳入（早期导入无计划发送日列时，视为今天可发）。
    """
    return conn.execute("""
        WITH chosen AS (
            SELECT e.id FROM emails e
            WHERE e.status='pending'
            AND (e.scheduled_date IS NULL OR e.scheduled_date<=?)
            AND LOWER(TRIM(e.contact_email)) NOT IN (
                SELECT LOWER(TRIM(contact_email))
                FROM emails
                WHERE status IN ('bounced', 'failed')
            )
            AND e.id = (
                SELECT e2.id FROM emails e2
                WHERE e2.contact_email = e.contact_email
                AND e2.status='pending'
                AND (e2.scheduled_date IS NULL OR e2.scheduled_date<=?)
                ORDER BY e2.sequence_day ASC, e2.id ASC
                LIMIT 1
            )
        )
        SELECT em.* FROM emails em
        INNER JOIN chosen c ON em.id = c.id
        ORDER BY (SELECT COUNT(*) FROM emails e2 WHERE e2.contact_email=em.contact_email AND e2.status='sent') DESC,
                 COALESCE(em.scheduled_date,'') ASC, em.sequence_day ASC, em.id ASC
    """, (today_str, today_str)).fetchall()

def mark_sent(conn, email_id, from_addr=None):
    conn.execute("UPDATE emails SET status='sent', sent_at=datetime('now') WHERE id=?", (email_id,))
    conn.execute("INSERT INTO send_log (email_id, action, from_addr) VALUES (?, 'sent', ?)", (email_id, from_addr or ""))
    conn.commit()


def get_today_sent_count(conn, from_addr, today_str):
    """某发件邮箱今天已发数量"""
    r = conn.execute("""
        SELECT COUNT(*) as c FROM send_log
        WHERE action='sent' AND from_addr=? AND date(created_at)=date(?)
    """, (from_addr or "", today_str)).fetchone()
    return r["c"] if r else 0

def mark_bounced(conn, email_id):
    conn.execute("UPDATE emails SET status='bounced' WHERE id=?", (email_id,))
    conn.execute("INSERT INTO send_log (email_id, action) VALUES (?, 'bounced')", (email_id,))
    conn.commit()

def mark_failed(conn, email_id):
    conn.execute("UPDATE emails SET status='failed' WHERE id=?", (email_id,))
    conn.execute("INSERT INTO send_log (email_id, action) VALUES (?, 'failed')", (email_id,))
    conn.commit()

def mark_replied(conn, brand_name):
    conn.execute("UPDATE emails SET status='skipped' WHERE brand_name=? AND status IN ('draft','pending')", (brand_name,))
    conn.commit()
