"""3_邮件群发 — 审阅  python review.py"""
import textwrap
from db import init_db, get_conn

def main():
    init_db()
    conn = get_conn()
    rows = conn.execute("SELECT * FROM emails WHERE status='draft' ORDER BY brand_name, sequence_day").fetchall()
    if not rows:
        print("\n✅ 无待审阅草稿。请先运行 import_emails.py 导入待发邮件。\n")
        return
    total = len(rows)
    approved = 0
    print(f"\n{'━'*55}\n  审阅 — 共 {total} 封  |  Y=放行  E=编辑  S=跳过  Q=退出\n{'━'*55}")
    for i, r in enumerate(rows, 1):
        print(f"\n[{i}/{total}] {r['brand_name']} | {r['contact_email']}")
        print(f"Subject: {r['subject']}")
        print("-"*55)
        for line in r["body"].split("\n"):
            print(textwrap.fill(line, width=52, initial_indent="  ", subsequent_indent="  ") if line.strip() else "")
        print("="*55)
        while True:
            c = input("  [Y/e/s/q]: ").strip().lower()
            if c in ("","y"):
                conn.execute("UPDATE emails SET status='pending' WHERE id=?", (r["id"],))
                conn.commit()
                approved += 1
                break
            elif c == "e":
                s = input("  新Subject (回车保持): ").strip()
                if not s: s = r["subject"]
                print("  新正文 (输入END结束):")
                lines = []
                while True:
                    l = input()
                    if l.strip().upper() == "END": break
                    lines.append(l)
                b = "\n".join(lines).strip() if lines else r["body"]
                conn.execute("UPDATE emails SET subject=?, body=?, status='pending' WHERE id=?", (s, b, r["id"]))
                conn.commit()
                approved += 1
                break
            elif c == "s":
                break
            elif c == "q":
                print(f"\n退出。已放行 {approved} 封。\n")
                return
    print(f"\n✅ 审阅完成。放行 {approved} 封。下一步: python send.py\n")

if __name__ == "__main__":
    main()
