# -*- coding: utf-8 -*-
"""
T382 — Thêm cột zq_code vào vn_person_authority (Admin chọn phương án 1, 2026-11-10).

  - ADD COLUMN zq_code TEXT (mặc định NULL cho mọi dòng).
  - CREATE UNIQUE INDEX (chỉ áp dụng cho dòng có zq_code khác NULL).
  - KHÔNG gán mã cho dòng nào ở bước này. Việc gán mã làm ở bước sau,
    khi Admin đã chốt định dạng mã (ví dụ Z00xxx) và quy tắc cấp mã.
  - Không xóa dòng, không đổi id/slug/dila_id/status.

Rollback (additive): DROP INDEX idx_vpa_zq_code; ALTER TABLE vn_person_authority DROP COLUMN zq_code;

Chế độ:
  python scripts/t382_add_zq_code.py            (mặc định --dry-run)
  python scripts/t382_add_zq_code.py --apply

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
COL = 'zq_code'
IDX = 'idx_vpa_zq_code'


def plan(conn):
    out = []
    cols = [r[1] for r in conn.execute("PRAGMA table_info(vn_person_authority)")]
    if COL in cols:
        out.append(f"{COL}: đã tồn tại — bỏ qua ADD COLUMN")
        add_col = False
    else:
        out.append(f"{COL}: chưa có -> ADD COLUMN {COL} TEXT")
        add_col = True
    idx = conn.execute("SELECT name FROM sqlite_master WHERE type='index' AND name=?", (IDX,)).fetchone()
    if idx:
        out.append(f"{IDX}: đã tồn tại — bỏ qua")
        add_idx = False
    else:
        out.append(f"{IDX}: chưa có -> CREATE UNIQUE INDEX (partial, WHERE {COL} IS NOT NULL)")
        add_idx = True
    total = conn.execute("SELECT COUNT(*) FROM vn_person_authority").fetchone()[0]
    out.append(f"tổng dòng vn_person_authority: {total} (không gán mã ở bước này)")
    return out, add_col, add_idx


def apply(db):
    os.makedirs(BACKUP_DIR, exist_ok=True)
    backup = os.path.join(BACKUP_DIR, f"lineage_pre_t382_{datetime.now():%Y%m%d_%H%M%S}.db")
    shutil.copy2(db, backup)
    print(f"[backup] {backup}")
    conn = sqlite3.connect(db)
    try:
        with conn:
            if not _has_col(conn):
                conn.execute(f"ALTER TABLE vn_person_authority ADD COLUMN {COL} TEXT")
            conn.execute(f"CREATE UNIQUE INDEX IF NOT EXISTS {IDX} ON vn_person_authority({COL}) WHERE {COL} IS NOT NULL")
        ok = conn.execute("PRAGMA quick_check").fetchone()[0]
        print(f"quick_check = {ok}")
        return 0 if ok == 'ok' else 1
    finally:
        conn.close()


def _has_col(conn):
    return COL in [r[1] for r in conn.execute("PRAGMA table_info(vn_person_authority)")]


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
    lines, add_col, add_idx = plan(conn)
    conn.close()
    for line in lines:
        print(line)
    if not args.apply:
        print("DRY-RUN: chưa ghi. Dùng --apply để thực hiện.")
        return 0
    if not (add_col or add_idx):
        print("Không có gì để làm — đã áp dụng trước đó.")
        return 0
    return apply(args.db)


if __name__ == '__main__':
    sys.exit(main())
