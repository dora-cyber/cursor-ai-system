"""3_邮件群发 — 数据库"""
import sqlite3
from pathlib import Path
from datetime import datetime
from config import DB_PATH, MAX_EMAILS_PER_CAMPAIGN

def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def _migrate(conn):
    def _safe_add_column(sql: str):
        try:
            conn.execute(sql)
        except sqlite3.OperationalError as e:
            if "duplicate column name" not in str(e).lower():
                raise

    cur = conn.execute("PRAGMA table_info(emails)")
    cols = {row[1] for row in cur.fetchall()}
    if "contact_name" not in cols:
        conn.execute("ALTER TABLE emails ADD COLUMN contact_name TEXT")
    if "company_name" not in cols:
        conn.execute("ALTER TABLE emails ADD COLUMN company_name TEXT")
    if "priority" not in cols:
        conn.execute("ALTER TABLE emails ADD COLUMN priority INTEGER NOT NULL DEFAULT 2")
    if "retry_count" not in cols:
        conn.execute("ALTER TABLE emails ADD COLUMN retry_count INTEGER NOT NULL DEFAULT 0")
    if "campaign_id" not in cols:
        conn.execute("ALTER TABLE emails ADD COLUMN campaign_id INTEGER")
    if "scheduled_at" not in cols:
        conn.execute("ALTER TABLE emails ADD COLUMN scheduled_at TEXT")
    cur = conn.execute("PRAGMA table_info(send_log)")
    slog_cols = {row[1] for row in cur.fetchall()}
    if "from_addr" not in slog_cols:
        conn.execute("ALTER TABLE send_log ADD COLUMN from_addr TEXT")
    cur = conn.execute("PRAGMA table_info(campaign_contacts)")
    ccols = {row[1] for row in cur.fetchall()}
    if "language" not in ccols:
        conn.execute("ALTER TABLE campaign_contacts ADD COLUMN language TEXT")
    cur = conn.execute("PRAGMA table_info(campaigns)")
    campaign_cols = {row[1] for row in cur.fetchall()}
    if "instruction" not in campaign_cols:
        _safe_add_column("ALTER TABLE campaigns ADD COLUMN instruction TEXT DEFAULT ''")
    if "use_api_requested" not in campaign_cols:
        _safe_add_column("ALTER TABLE campaigns ADD COLUMN use_api_requested INTEGER NOT NULL DEFAULT 0")
    if "sequence_prompts" not in campaign_cols:
        _safe_add_column("ALTER TABLE campaigns ADD COLUMN sequence_prompts TEXT DEFAULT ''")
    if "send_stop_requested" not in campaign_cols:
        _safe_add_column("ALTER TABLE campaigns ADD COLUMN send_stop_requested INTEGER NOT NULL DEFAULT 0")
    if "send_total" not in campaign_cols:
        _safe_add_column("ALTER TABLE campaigns ADD COLUMN send_total INTEGER NOT NULL DEFAULT 0")
    if "send_processed" not in campaign_cols:
        _safe_add_column("ALTER TABLE campaigns ADD COLUMN send_processed INTEGER NOT NULL DEFAULT 0")
    if "send_success" not in campaign_cols:
        _safe_add_column("ALTER TABLE campaigns ADD COLUMN send_success INTEGER NOT NULL DEFAULT 0")
    if "send_failed" not in campaign_cols:
        _safe_add_column("ALTER TABLE campaigns ADD COLUMN send_failed INTEGER NOT NULL DEFAULT 0")
    if "send_current_email" not in campaign_cols:
        _safe_add_column("ALTER TABLE campaigns ADD COLUMN send_current_email TEXT DEFAULT ''")
    if "send_started_at" not in campaign_cols:
        _safe_add_column("ALTER TABLE campaigns ADD COLUMN send_started_at TEXT")
    if "send_finished_at" not in campaign_cols:
        _safe_add_column("ALTER TABLE campaigns ADD COLUMN send_finished_at TEXT")
    if "send_last_error" not in campaign_cols:
        _safe_add_column("ALTER TABLE campaigns ADD COLUMN send_last_error TEXT DEFAULT ''")
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS template_library (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            category TEXT,
            language TEXT DEFAULT 'EN',
            subject TEXT,
            body TEXT,
            source TEXT,
            campaign_id INTEGER,
            created_at TEXT DEFAULT (datetime('now')),
            updated_at TEXT DEFAULT (datetime('now'))
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS manual_send_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            to_email TEXT,
            template_id INTEGER,
            subject TEXT,
            status TEXT,
            note TEXT,
            created_at TEXT DEFAULT (datetime('now'))
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS campaign_template_images (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            campaign_id INTEGER NOT NULL,
            route TEXT NOT NULL,
            sequence_day INTEGER NOT NULL,
            language TEXT NOT NULL DEFAULT 'EN',
            image_path TEXT NOT NULL,
            sort_order INTEGER NOT NULL DEFAULT 0,
            insert_position TEXT NOT NULL DEFAULT 'before_signature',
            display_width INTEGER NOT NULL DEFAULT 100,
            display_height INTEGER NOT NULL DEFAULT 220,
            created_at TEXT DEFAULT (datetime('now'))
        )
        """
    )
    cur = conn.execute("PRAGMA table_info(campaign_template_images)")
    cti_cols = {row[1] for row in cur.fetchall()}
    if "insert_position" not in cti_cols:
        conn.execute(
            "ALTER TABLE campaign_template_images ADD COLUMN insert_position TEXT NOT NULL DEFAULT 'before_signature'"
        )
    if "display_width" not in cti_cols:
        conn.execute(
            "ALTER TABLE campaign_template_images ADD COLUMN display_width INTEGER NOT NULL DEFAULT 100"
        )
    if "display_height" not in cti_cols:
        conn.execute(
            "ALTER TABLE campaign_template_images ADD COLUMN display_height INTEGER NOT NULL DEFAULT 220"
        )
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
            scheduled_at TEXT,
            subject TEXT,
            body TEXT,
            angle_key TEXT,
            route TEXT,
            status TEXT DEFAULT 'draft',
            priority INTEGER NOT NULL DEFAULT 2,
            retry_count INTEGER NOT NULL DEFAULT 0,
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
        CREATE TABLE IF NOT EXISTS campaigns (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            country TEXT,
            route TEXT,
            csv_path TEXT,
            instruction TEXT DEFAULT '',
            use_api_requested INTEGER NOT NULL DEFAULT 0,
            sequence_prompts TEXT DEFAULT '',
            send_stop_requested INTEGER NOT NULL DEFAULT 0,
            send_total INTEGER NOT NULL DEFAULT 0,
            send_processed INTEGER NOT NULL DEFAULT 0,
            send_success INTEGER NOT NULL DEFAULT 0,
            send_failed INTEGER NOT NULL DEFAULT 0,
            send_current_email TEXT DEFAULT '',
            send_started_at TEXT,
            send_finished_at TEXT,
            send_last_error TEXT DEFAULT '',
            status TEXT DEFAULT 'created',
            created_at TEXT DEFAULT (datetime('now')),
            updated_at TEXT DEFAULT (datetime('now'))
        );
        CREATE TABLE IF NOT EXISTS campaign_contacts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            campaign_id INTEGER NOT NULL,
            contact_email TEXT NOT NULL,
            contact_name TEXT,
            company_name TEXT,
            country TEXT,
            route TEXT,
            language TEXT,
            created_at TEXT DEFAULT (datetime('now'))
        );
        CREATE TABLE IF NOT EXISTS suppression_list (
            email TEXT PRIMARY KEY,
            reason TEXT,
            source TEXT,
            created_at TEXT DEFAULT (datetime('now'))
        );
        CREATE TABLE IF NOT EXISTS campaign_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            campaign_id INTEGER,
            action TEXT,
            status TEXT,
            message TEXT,
            created_at TEXT DEFAULT (datetime('now'))
        );
        CREATE TABLE IF NOT EXISTS template_library (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            category TEXT,
            language TEXT DEFAULT 'EN',
            subject TEXT,
            body TEXT,
            source TEXT,
            campaign_id INTEGER,
            created_at TEXT DEFAULT (datetime('now')),
            updated_at TEXT DEFAULT (datetime('now'))
        );
        CREATE TABLE IF NOT EXISTS manual_send_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            to_email TEXT,
            template_id INTEGER,
            subject TEXT,
            status TEXT,
            note TEXT,
            created_at TEXT DEFAULT (datetime('now'))
        );
        CREATE TABLE IF NOT EXISTS campaign_template_images (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            campaign_id INTEGER NOT NULL,
            route TEXT NOT NULL,
            sequence_day INTEGER NOT NULL,
            language TEXT NOT NULL DEFAULT 'EN',
            image_path TEXT NOT NULL,
            sort_order INTEGER NOT NULL DEFAULT 0,
            insert_position TEXT NOT NULL DEFAULT 'before_signature',
            display_width INTEGER NOT NULL DEFAULT 100,
            display_height INTEGER NOT NULL DEFAULT 220,
            created_at TEXT DEFAULT (datetime('now'))
        );
    """)
    conn.commit()
    _migrate(conn)
    return conn

def email_exists(conn, brand_name, sequence_day, contact_email=None):
    """检查某品牌某序列日是否已有草稿/待发邮件（用于 generate.py 去重）"""
    if contact_email:
        row = conn.execute(
            "SELECT 1 FROM emails WHERE brand_name=? AND sequence_day=? AND contact_email=? AND status IN ('draft','pending','sent') LIMIT 1",
            (brand_name, sequence_day, contact_email)
        ).fetchone()
    else:
        row = conn.execute(
            "SELECT 1 FROM emails WHERE brand_name=? AND sequence_day=? AND status IN ('draft','pending','sent') LIMIT 1",
            (brand_name, sequence_day)
        ).fetchone()
    return row is not None


def save_email(conn, brand_name, contact_email, day, scheduled_date, subject, body, angle_key="custom", route="custom", contact_name=None, company_name=None, priority=2, campaign_id=None, scheduled_at=None):
    conn.execute("""
        INSERT INTO emails (brand_name, contact_email, contact_name, company_name, sequence_day, scheduled_date, scheduled_at, subject, body, angle_key, route, status, priority, campaign_id)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,'draft',?,?)
    """, (brand_name, contact_email, contact_name, company_name, day, scheduled_date, scheduled_at, subject, body, angle_key, route, priority, campaign_id))
    conn.commit()

def get_pending_emails(conn, now_str, campaign_id=None):
    """
    序列邮件：每人每天最多一封。
    同一联系人有多封待发时，只取 sequence_day 最小（其次 id 最小）的一封。
    排序优先级：priority ASC（1=高优先）→ 已进入序列的联系人 → scheduled_date → sequence_day

    优先按 scheduled_at（小时级）调度；旧数据兼容 scheduled_date（天级）。
    bounced / failed 联系人后续都不再继续推进，避免影响域名信誉。
    """
    campaign_filter = ""
    campaign_limit_filter = ""
    today_str = (now_str or "").split(" ", 1)[0]
    params = [now_str, today_str, MAX_EMAILS_PER_CAMPAIGN, now_str, today_str, MAX_EMAILS_PER_CAMPAIGN]
    if campaign_id is not None:
        campaign_filter = " AND e.campaign_id=? "
        campaign_limit_filter = """
            AND (
                SELECT COUNT(*) FROM emails es
                WHERE es.contact_email = e.contact_email
                AND es.status='sent'
                AND es.campaign_id=e.campaign_id
            ) < ?
        """
        params.append(campaign_id)
        params.append(MAX_EMAILS_PER_CAMPAIGN)

    return conn.execute(f"""
        WITH chosen AS (
            SELECT e.id FROM emails e
            WHERE e.status='pending'
            AND (
                (e.scheduled_at IS NOT NULL AND e.scheduled_at<=?)
                OR
                (e.scheduled_at IS NULL AND (e.scheduled_date IS NULL OR e.scheduled_date<=?))
            )
            AND e.sequence_day <= ?
            AND LOWER(TRIM(e.contact_email)) NOT IN (
                SELECT LOWER(TRIM(contact_email))
                FROM emails
                WHERE status IN ('bounced', 'failed')
            )
            AND LOWER(TRIM(e.contact_email)) NOT IN (SELECT LOWER(TRIM(email)) FROM suppression_list)
            AND e.id = (
                SELECT e2.id FROM emails e2
                WHERE e2.contact_email = e.contact_email
                AND e2.status='pending'
                AND (
                    (e2.scheduled_at IS NOT NULL AND e2.scheduled_at<=?)
                    OR
                    (e2.scheduled_at IS NULL AND (e2.scheduled_date IS NULL OR e2.scheduled_date<=?))
                )
                AND e2.sequence_day <= ?
                ORDER BY e2.sequence_day ASC, e2.id ASC
                LIMIT 1
            )
            {campaign_filter}
            {campaign_limit_filter}
        )
        SELECT em.* FROM emails em
        INNER JOIN chosen c ON em.id = c.id
        ORDER BY em.priority ASC,
                 (SELECT COUNT(*) FROM emails e2 WHERE e2.contact_email=em.contact_email AND e2.status='sent') DESC,
                 COALESCE(em.scheduled_at, em.scheduled_date, '') ASC, em.sequence_day ASC, em.id ASC
    """, params).fetchall()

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
    """临时失败（网络/限流），累加 retry_count，下次仍可重试（最多5次后放弃）"""
    conn.execute("UPDATE emails SET status='failed', retry_count=retry_count+1 WHERE id=?", (email_id,))
    conn.execute("INSERT INTO send_log (email_id, action) VALUES (?, 'failed')", (email_id,))
    conn.commit()

def mark_replied(conn, brand_name):
    conn.execute("UPDATE emails SET status='skipped' WHERE brand_name=? AND status IN ('draft','pending')", (brand_name,))
    conn.commit()


def mark_replied_by_email(conn, contact_email):
    conn.execute(
        "UPDATE emails SET status='skipped' WHERE LOWER(TRIM(contact_email))=LOWER(TRIM(?)) AND status IN ('draft','pending','failed')",
        (contact_email,),
    )
    conn.commit()


def suppress_contact(conn, contact_email, reason="unsubscribe", source="imap"):
    conn.execute(
        """
        INSERT INTO suppression_list (email, reason, source)
        VALUES (LOWER(TRIM(?)), ?, ?)
        ON CONFLICT(email) DO UPDATE SET reason=excluded.reason, source=excluded.source
        """,
        (contact_email, reason, source),
    )
    conn.commit()


def create_campaign(conn, name, country="", route="", csv_path="", instruction="", use_api_requested=False, sequence_prompts=""):
    conn.execute(
        "INSERT INTO campaigns (name, country, route, csv_path, instruction, use_api_requested, sequence_prompts, status) VALUES (?,?,?,?,?,?,?,'created')",
        (
            name,
            country,
            route,
            str(csv_path or ""),
            str(instruction or "").strip(),
            1 if use_api_requested else 0,
            str(sequence_prompts or "").strip(),
        ),
    )
    conn.commit()
    row = conn.execute("SELECT last_insert_rowid() AS id").fetchone()
    return row["id"]


def update_campaign_status(conn, campaign_id, status):
    conn.execute(
        "UPDATE campaigns SET status=?, updated_at=datetime('now') WHERE id=?",
        (status, campaign_id),
    )
    conn.commit()


def reset_campaign_send_progress(conn, campaign_id, total=0):
    conn.execute(
        """
        UPDATE campaigns
        SET send_stop_requested=0,
            send_total=?,
            send_processed=0,
            send_success=0,
            send_failed=0,
            send_current_email='',
            send_started_at=datetime('now'),
            send_finished_at=NULL,
            send_last_error='',
            updated_at=datetime('now')
        WHERE id=?
        """,
        (int(total or 0), campaign_id),
    )
    conn.commit()


def update_campaign_send_progress(
    conn,
    campaign_id,
    *,
    total=None,
    processed=None,
    success=None,
    failed=None,
    current_email=None,
    last_error=None,
):
    sets = ["updated_at=datetime('now')"]
    params = []
    if total is not None:
        sets.append("send_total=?")
        params.append(int(total))
    if processed is not None:
        sets.append("send_processed=?")
        params.append(int(processed))
    if success is not None:
        sets.append("send_success=?")
        params.append(int(success))
    if failed is not None:
        sets.append("send_failed=?")
        params.append(int(failed))
    if current_email is not None:
        sets.append("send_current_email=?")
        params.append(str(current_email or ""))
    if last_error is not None:
        sets.append("send_last_error=?")
        params.append(str(last_error or ""))
    if len(sets) == 1:
        return
    params.append(campaign_id)
    conn.execute(f"UPDATE campaigns SET {', '.join(sets)} WHERE id=?", params)
    conn.commit()


def request_campaign_send_stop(conn, campaign_id):
    conn.execute(
        "UPDATE campaigns SET send_stop_requested=1, updated_at=datetime('now') WHERE id=?",
        (campaign_id,),
    )
    conn.commit()


def clear_campaign_send_stop(conn, campaign_id):
    conn.execute(
        "UPDATE campaigns SET send_stop_requested=0, updated_at=datetime('now') WHERE id=?",
        (campaign_id,),
    )
    conn.commit()


def finish_campaign_send_progress(conn, campaign_id, last_error=""):
    conn.execute(
        """
        UPDATE campaigns
        SET send_stop_requested=0,
            send_current_email='',
            send_finished_at=datetime('now'),
            send_last_error=?,
            updated_at=datetime('now')
        WHERE id=?
        """,
        (str(last_error or ""), campaign_id),
    )
    conn.commit()


def get_campaign(conn, campaign_id):
    return conn.execute("SELECT * FROM campaigns WHERE id=?", (campaign_id,)).fetchone()


def list_campaigns(conn, limit=50):
    return conn.execute(
        "SELECT * FROM campaigns ORDER BY id DESC LIMIT ?",
        (limit,),
    ).fetchall()


def add_campaign_contacts(conn, campaign_id, contacts):
    conn.executemany(
        """
        INSERT INTO campaign_contacts (campaign_id, contact_email, contact_name, company_name, country, route, language)
        VALUES (?,?,?,?,?,?,?)
        """,
        [
            (
                campaign_id,
                str(c.get("邮箱", "")).strip().lower(),
                str(c.get("联系人", "")).strip(),
                str(c.get("公司名", "") or c.get("品牌", "")).strip(),
                str(c.get("国家", "")).strip(),
                str(c.get("route", "")).strip(),
                str(c.get("language", "")).strip().upper(),
            )
            for c in contacts
            if str(c.get("邮箱", "")).strip()
        ],
    )
    conn.commit()


def count_campaign_contacts(conn, campaign_id):
    row = conn.execute(
        "SELECT COUNT(*) AS c FROM campaign_contacts WHERE campaign_id=?",
        (campaign_id,),
    ).fetchone()
    return row["c"] if row else 0


def append_campaign_log(conn, campaign_id, action, status, message=""):
    conn.execute(
        "INSERT INTO campaign_logs (campaign_id, action, status, message) VALUES (?,?,?,?)",
        (campaign_id, action, status, message),
    )
    conn.commit()


def list_campaign_logs(conn, campaign_id, limit=100):
    return conn.execute(
        "SELECT * FROM campaign_logs WHERE campaign_id=? ORDER BY id DESC LIMIT ?",
        (campaign_id, limit),
    ).fetchall()


def set_campaign_template_images(conn, campaign_id, route, sequence_day, language, image_paths):
    conn.execute(
        """
        DELETE FROM campaign_template_images
        WHERE campaign_id=? AND route=? AND sequence_day=? AND language=?
        """,
        (campaign_id, route, sequence_day, language),
    )
    conn.executemany(
        """
        INSERT INTO campaign_template_images (campaign_id, route, sequence_day, language, image_path, sort_order)
        VALUES (?,?,?,?,?,?)
        """,
        [
            (campaign_id, route, sequence_day, language, p, i)
            for i, p in enumerate(image_paths, 1)
            if p
        ],
    )
    conn.commit()


def get_campaign_template_images(conn, campaign_id, route, sequence_day, language):
    rows = conn.execute(
        """
        SELECT image_path
        FROM campaign_template_images
        WHERE campaign_id=? AND route=? AND sequence_day=? AND language=?
        ORDER BY sort_order ASC, id ASC
        """,
        (campaign_id, route, sequence_day, language),
    ).fetchall()
    return [r["image_path"] for r in rows]


def list_campaign_template_image_rows(conn, campaign_id, route, sequence_day, language):
    return conn.execute(
        """
        SELECT id, image_path, sort_order, insert_position, display_width, display_height, created_at
        FROM campaign_template_images
        WHERE campaign_id=? AND route=? AND sequence_day=? AND language=?
        ORDER BY sort_order ASC, id ASC
        """,
        (campaign_id, route, sequence_day, language),
    ).fetchall()


def upsert_campaign_template_image(
    conn,
    campaign_id,
    route,
    sequence_day,
    language,
    slot,
    image_path,
    insert_position="before_signature",
    display_width=100,
    display_height=220,
):
    old_row = conn.execute(
        """
        SELECT id, image_path
        FROM campaign_template_images
        WHERE campaign_id=? AND route=? AND sequence_day=? AND language=? AND sort_order=?
        LIMIT 1
        """,
        (campaign_id, route, sequence_day, language, slot),
    ).fetchone()
    conn.execute(
        """
        DELETE FROM campaign_template_images
        WHERE campaign_id=? AND route=? AND sequence_day=? AND language=? AND sort_order=?
        """,
        (campaign_id, route, sequence_day, language, slot),
    )
    conn.execute(
        """
        INSERT INTO campaign_template_images
        (campaign_id, route, sequence_day, language, image_path, sort_order, insert_position, display_width, display_height)
        VALUES (?,?,?,?,?,?,?,?,?)
        """,
        (
            campaign_id,
            route,
            sequence_day,
            language,
            image_path,
            slot,
            insert_position,
            display_width,
            display_height,
        ),
    )
    conn.commit()
    return old_row["image_path"] if old_row else None


def update_campaign_template_image_meta(conn, image_id, insert_position, display_width, display_height):
    conn.execute(
        """
        UPDATE campaign_template_images
        SET insert_position=?, display_width=?, display_height=?
        WHERE id=?
        """,
        (insert_position, display_width, display_height, image_id),
    )
    conn.commit()


def delete_campaign_template_image(conn, image_id):
    row = conn.execute(
        "SELECT image_path FROM campaign_template_images WHERE id=?",
        (image_id,),
    ).fetchone()
    if not row:
        return None
    conn.execute("DELETE FROM campaign_template_images WHERE id=?", (image_id,))
    conn.commit()
    return row["image_path"]


def get_email_template_images(conn, email_row):
    language_row = conn.execute(
        """
        SELECT COALESCE(NULLIF(UPPER(TRIM(language)), ''), 'EN') AS language
        FROM campaign_contacts
        WHERE campaign_id=?
          AND LOWER(TRIM(contact_email))=LOWER(TRIM(?))
        LIMIT 1
        """,
        (email_row["campaign_id"], email_row["contact_email"]),
    ).fetchone()
    language = language_row["language"] if language_row else "EN"
    rows = list_campaign_template_image_rows(
        conn,
        email_row["campaign_id"],
        email_row["route"] or "",
        int(email_row["sequence_day"] or 1),
        language,
    )
    return [
        {
            "id": r["id"],
            "path": r["image_path"],
            "slot": r["sort_order"],
            "insert_position": (r["insert_position"] or "before_signature").strip() or "before_signature",
            "display_width": int(r["display_width"] or 100),
            "display_height": int(r["display_height"] or 220),
        }
        for r in rows
    ]
