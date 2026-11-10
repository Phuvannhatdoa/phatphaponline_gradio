# -*- coding: utf-8 -*-
"""
T381f — Xác nhận hai bản ghi Tào Động theo số đời toàn cục (Admin 2026-11-10).

  - dong_son_luong_gioi (Động Sơn Lương Giới, A009489): Khai Tổ Tào Động, đời 38.
  - tao_son_ban_tich   (Tào Sơn Bản Tịch,      A009449): đời 39, đời thứ 2 của Tào Động.

Việc làm: status 'pending' -> 'verified' cho cả hai. Không đổi is_lineage_founder,
generation_order, dila_id. Không xóa dòng.

Chế độ:
  python scripts/t381f_tao_dong_verify.py            (mặc định --dry-run)
  python scripts/t381f_tao_dong_verify.py --apply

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
IDS = ['dong_son_luong_gioi', 'tao_son_ban_tich']


def plan(conn):
    out = []
    for vid in IDS:
        r = conn.execute("SELECT status FROM vn_person_authority WHERE id=?", (vid,)).fetchone()
        if not r:
            out.append(f"{vid}: KHÔNG TỒN TẠI — bỏ qua")
        elif r[0] == 'verified':
            out.append(f"{vid}: đã verified — bỏ qua")
        else:
            out.append(f"{vid}: status '{r[0]}' -> verified")
    return out


def apply(db):
    os.makedirs(BACKUP_DIR, exist_ok=True)
    backup = os.path.join(BACKUP_DIR, f"lineage_pre_t381f_{datetime.now():%Y%m%d_%H%M%S}.db")
    shutil.copy2(db, backup)
    print(f"[backup] {backup}")
    conn = sqlite3.connect(db)
    try:
        with conn:
            for vid in IDS:
                conn.execute("UPDATE vn_person_authority SET status='verified' "
                             "WHERE id=? AND status='pending'", (vid,))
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
    for line in plan(conn):
        print(line)
    conn.close()
    if not args.apply:
        print("DRY-RUN: chưa ghi. Dùng --apply để thực hiện.")
        return 0
    return apply(args.db)


if __name__ == '__main__':
    sys.exit(main())
