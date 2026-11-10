# -*- coding: utf-8 -*-
"""
T384 — Thêm cột verified_by, verified_at vào vn_person_authority (Admin 2026-11-10).

  - ADD COLUMN verified_by TEXT: ai xác nhận dòng (ví dụ 'Admin').
  - ADD COLUMN verified_at TEXT: thời điểm xác nhận (ISO, ví dụ 2026-11-10).
  - Chỉ thêm cột, mặc định NULL. Không đổi dữ liệu dòng nào, không xóa dòng.
  - Không tự điền giá trị ở bước này.

Rollback (additive): ALTER TABLE vn_person_authority DROP COLUMN verified_by;
                     ALTER TABLE vn_person_authority DROP COLUMN verified_at;

Chế độ:
  python scripts/t384_add_zq_verified_cols.py            (mặc định --dry-run)
  python scripts/t384_add_zq_verified_cols.py --apply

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
COLS = [('verified_by', 'TEXT'), ('verified_at', 'TEXT')]


def _cols(conn):
    return [r[1] for r in conn.execute("PRAGMA table_info(vn_person_authority)")]


def plan(conn):
    have = _cols(conn)
    if not have:
        # PRAGMA table_info trả rỗng khi bảng không tồn tại — phải dừng, không báo "chưa có".
        return ["DỪNG: không có bảng vn_person_authority trong DB này. "
                "Kiểm tra đang đứng ở thư mục daoanh/ (không phải Dai_Tang_Kinh/)."], []
    out = []
    todo = []
    for name, typ in COLS:
        if name in have:
            out.append(f"{name}: đã tồn tại — bỏ qua")
        else:
            out.append(f"{name}: chưa có -> ADD COLUMN {name} {typ}")
            todo.append((name, typ))
    return out, todo


def apply(db, todo):
    os.makedirs(BACKUP_DIR, exist_ok=True)
    backup = os.path.join(BACKUP_DIR, f"lineage_pre_t384_{datetime.now():%Y%m%d_%H%M%S}.db")
    shutil.copy2(db, backup)
    print(f"[backup] {backup}")
    conn = sqlite3.connect(db)
    try:
        with conn:
            for name, typ in todo:
                if name not in _cols(conn):
                    conn.execute(f"ALTER TABLE vn_person_authority ADD COLUMN {name} {typ}")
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
    lines, todo = plan(conn)
    conn.close()
    for line in lines:
        print(line)
    if not args.apply:
        print("DRY-RUN: chưa ghi. Dùng --apply để thực hiện.")
        return 0
    if not todo:
        print("Không có gì để làm — đã áp dụng trước đó.")
        return 0
    return apply(args.db, todo)


if __name__ == '__main__':
    sys.exit(main())
