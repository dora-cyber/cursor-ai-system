"""
数据库操作
"""

import sqlite3
from config import DB_PATH


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_conn()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS emails (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            brand_name    TEXT NOT NULL,
            contact_email TEXT NOT NULL,
            sequence_day  INTEGER NOT NULL,
            scheduled_date TEXT,
            subject       TEXT,
            body          TEXT,
            angle_key     TEXT,
            route         TEXT,
            status        TEXT DEFAULT 'draft',
            sent_at       TEXT,
            replied_at    TEXT,
            created_at    TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS send_log (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            email_id   INTEGER,
            action     TEXT,
            note       TEXT,
            created_at TEXT DEFAULT (datetime('now'))
        );
    """)
    conn.commit()
    return conn


def email_exists(conn, brand_name, day):
    row = conn.execute(
        "SELECT id FROM emails WHERE brand_name=? AND sequence_day=?",
        (brand_name, day)
    ).fetchone()
    return row is not None


def save_email(conn, brand_name, contact_email, day,
               scheduled_date, subject, body, angle_key, route):
    conn.execute("""
        INSERT INTO emails
        (brand_name, contact_email, sequence_day, scheduled_date,
         subject, body, angle_key, route, status)
        VALUES (?,?,?,?,?,?,?,?,'draft')
    """, (brand_name, contact_email, day,
          scheduled_date, subject, body, angle_key, route))
    conn.commit()


def get_pending_emails(conn, today_str):
    return conn.execute("""
        SELECT * FROM emails
        WHERE status = 'pending'
          AND scheduled_date <= ?
        ORDER BY scheduled_date ASC
    """, (today_str,)).fetchall()


def mark_sent(conn, email_id):
    conn.execute("""
        UPDATE emails SET status='sent', sent_at=datetime('now')
        WHERE id=?
    """, (email_id,))
    conn.execute(
        "INSERT INTO send_log (email_id, action) VALUES (?, 'sent')",
        (email_id,)
    )
    conn.commit()


def mark_replied(conn, brand_name):
    """收到回复后，把该品牌所有未发的邮件标记为 skipped"""
    conn.execute("""
        UPDATE emails SET status='skipped'
        WHERE brand_name=? AND status IN ('draft','pending')
    """, (brand_name,))
    conn.execute("""
        INSERT INTO send_log (action, note)
        VALUES ('replied', ?)
    """, (f"Skipped remaining emails for {brand_name}",))
    conn.commit()
