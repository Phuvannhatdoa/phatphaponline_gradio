# -*- coding: utf-8 -*-
"""
T381g — Sửa DILA ID của Đạo Tuyên Luật Nam Sơn (Admin 2026-11-10).

  - dao_tuyen: dila_id A001544 (道瑄, Đạo Tuyên đời Minh — NGƯỜI KHÁC) -> A001519 (道宣, Nam Sơn luật sư).
  - name_zh: '' -> '道宣'.
Không xóa dòng. Nếu A001519 đã gắn cho dòng khác thì DỪNG, không ghi.

Chế độ:
  python scripts/t381g_dao_tuyen_dila.py            (mặc định --dry-run)
  python scripts/t381g_dao_tuyen_dila.py --apply

Chạy từ thư mục daoanh/.
"""
import argparse
import os
import shutil
import sqlite3
import sys
from datetime import datetime

DB_PATH = os.path.join('data', 'lineage.db')
BACKUP_DIR = os.path.join('data', 'backups')


def plan(conn):
    clash = conn.execute("SELECT id FROM vn_person_authority WHERE dila_id='A001519' AND id<>'dao_tuyen'").fetchall()
    if clash:
        return [f"DỪNG: A001519 đã gắn cho {clash} — không ghi"], False
    r = conn.execute("SELECT dila_id, name_zh FROM vn_person_authority WHERE id='dao_tuyen'").fetchone()
    if not r:
        return ["dao_tuyen: KHÔNG TỒN TẠI — dừng"], False
    if r[0] == 'A001519' and r[1] == '道宣':
        return ["dao_tuyen: đã đúng — bỏ qua"], False
    return [f"dao_tuyen: dila_id '{r[0]}' -> A001519; name_zh '{r[1] or ''}' -> 道宣"], True


def apply(db):
    os.makedirs(BACKUP_DIR, exist_ok=True)
    backup = os.path.join(BACKUP_DIR, f"lineage_pre_t381g_{datetime.now():%Y%m%d_%H%M%S}.db")
    shutil.copy2(db, backup)
    print(f"[backup] {backup}")
    conn = sqlite3.connect(db)
    try:
        with conn:
            conn.execute("UPDATE vn_person_authority SET dila_id='A001519', name_zh='道宣' "
                         "WHERE id='dao_tuyen' AND dila_id='A001544'")
        ok = conn.execute("PRAGMA quick_check").fetchone()[0]
        print(f"quick_check = {ok}")
        return 0 if ok == 'ok' else 1
    finally:
        conn.close()


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = p.add_mutually_exclusive_group()
    g.add_argument('--dry-run', action='store_true')
    g.add_argument('--apply', action='store_true')
    p.add_argument('--db', default=DB_PATH)
    args = p.parse_args()
    if not os.path.exists(args.db):
        print(f"Không tìm thấy DB: {args.db}. Chạy từ thư mục daoanh/.")
        return 1
    conn = sqlite3.connect(f'file:{args.db}?mode=ro', uri=True)
    lines, will_write = plan(conn)
    conn.close()
    for line in lines:
        print(line)
    if not args.apply:
        print("DRY-RUN: chưa ghi. Dùng --apply để thực hiện.")
        return 0
    if not will_write:
        return 1 if lines and lines[0].startswith('DỪNG') else 0
    return apply(args.db)


if __name__ == '__main__':
    sys.exit(main())
