"""
review.py — 人工审阅界面
=============================
用法：
  python review.py              审阅所有草稿邮件
  python review.py --brand 名称  只审阅指定品牌

操作说明：
  Y / 回车    ✅ 放行（改为 pending，等待发送）
  E           ✏️  编辑主题或正文后放行
  S           ⏭  跳过（保持 draft，下次继续审）
  Q           🚪 退出审阅
"""

import sys
import argparse
import textwrap

from db import get_conn


def show_email(row, index, total):
    print(f"\n{'═'*60}")
    print(f"  [{index}/{total}]  {row['brand_name']}  |  Day{row['sequence_day']}  |  {row['contact_email']}")
    print(f"  路由: {row['route']}  |  角度: {row['angle_key']}")
    print(f"  计划发送: {row['scheduled_date']}")
    print(f"{'─'*60}")
    print(f"  Subject: {row['subject']}")
    print(f"{'─'*60}")
    # 正文折行显示
    for line in row['body'].split('\n'):
        if line.strip():
            wrapped = textwrap.fill(line, width=58, initial_indent="  ",
                                    subsequent_indent="  ")
            print(wrapped)
        else:
            print()
    print(f"{'═'*60}")


def edit_email(row):
    print("\n  编辑模式（直接回车保持原内容）")
    new_subject = input(f"  新主题 [{row['subject'][:40]}...]: ").strip()
    if not new_subject:
        new_subject = row['subject']
    print("  粘贴新正文（输入 END 结束，直接输入 END 保持原正文）：")
    lines = []
    while True:
        line = input()
        if line.strip().upper() == "END":
            break
        lines.append(line)
    new_body = "\n".join(lines).strip() if lines else row['body']
    return new_subject, new_body


def run(filter_brand=None):
    conn = get_conn()

    query = "SELECT * FROM emails WHERE status='draft'"
    params = []
    if filter_brand:
        query += " AND brand_name=?"
        params.append(filter_brand)
    query += " ORDER BY brand_name, sequence_day"

    rows = conn.execute(query, params).fetchall()

    if not rows:
        print("\n✅  没有待审阅的草稿邮件。")
        print("   先运行 python generate.py 生成邮件。\n")
        return

    total = len(rows)
    approved = skipped = 0

    print(f"\n{'━'*60}")
    print(f"  邮件审阅  —  共 {total} 封草稿")
    print(f"  Y/回车=放行  E=编辑  S=跳过  Q=退出")
    print(f"{'━'*60}")

    for i, row in enumerate(rows, 1):
        show_email(row, i, total)

        while True:
            choice = input("\n  操作 [Y/e/s/q]: ").strip().lower()
            if choice in ("", "y"):
                conn.execute(
                    "UPDATE emails SET status='pending' WHERE id=?",
                    (row['id'],)
                )
                conn.commit()
                print("  ✅  已放行")
                approved += 1
                break
            elif choice == "e":
                new_subject, new_body = edit_email(row)
                conn.execute(
                    "UPDATE emails SET subject=?, body=?, status='pending' WHERE id=?",
                    (new_subject, new_body, row['id'])
                )
                conn.commit()
                print("  ✅  已编辑并放行")
                approved += 1
                break
            elif choice == "s":
                print("  ⏭  已跳过（保持草稿）")
                skipped += 1
                break
            elif choice == "q":
                print(f"\n  中途退出。已放行 {approved} 封，跳过 {skipped} 封。\n")
                sys.exit(0)
            else:
                print("  请输入 Y、E、S 或 Q")

    print(f"\n{'━'*60}")
    print(f"  审阅完成：放行 {approved} 封 | 跳过 {skipped} 封")
    print(f"  下一步：运行  python send.py  开始发送")
    print(f"{'━'*60}\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--brand", help="只审阅指定品牌")
    args = parser.parse_args()
    run(filter_brand=args.brand)
