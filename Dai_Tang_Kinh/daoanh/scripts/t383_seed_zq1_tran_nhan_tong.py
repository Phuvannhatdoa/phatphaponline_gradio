# -*- coding: utf-8 -*-
"""
T383 — Cấp mã ZQ Z00001 cho Trần Nhân Tông (Admin xác nhận 2026-11-10).

  - Tạo dòng mới vn_person_authority: id='tran_nhan_tong', zq_code='Z00001',
    name_vi='Trần Nhân Tông', entity_type='monk', status='verified'.
  - name_zh để NULL (Admin chưa xác nhận Hán tự; không tự điền).
  - generation_order, is_lineage_founder, dila_id để trống/0 (chưa có số liệu xác nhận).
  - ttl_filename NOT NULL trong schema -> ghi marker 'manual:zq:Z00001'.
  - Yêu cầu: cột zq_code đã có (chạy T382 --apply trước).
  - Dừng nếu slug tran_nhan_tong hoặc mã Z00001 đã tồn tại.

Chế độ:
  python scripts/t383_seed_zq1_tran_nhan_tong.py            (mặc định --dry-run)
  python scripts/t383_seed_zq1_tran_nhan_tong.py --apply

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
ROW = {
    'id': 'tran_nhan_tong',
    'zq_code': 'Z00001',
    'name_vi': 'Trần Nhân Tông',
    'entity_type': 'monk',
    'status': 'verified',
    'ttl_filename': 'manual:zq:Z00001',
}


def plan(conn):
    cols = [r[1] for r in conn.execute("PRAGMA table_info(vn_person_authority)")]
    if 'zq_code' not in cols:
        return ["DỪNG: cột zq_code chưa có — chạy t382_add_zq_code.py --apply trước"], False
    if conn.execute("SELECT 1 FROM vn_person_authority WHERE id=?", (ROW['id'],)).fetchone():
        return [f"DỪNG: id '{ROW['id']}' đã tồn tại — không ghi"], False
    if conn.execute("SELECT id FROM vn_person_authority WHERE zq_code=?", (ROW['zq_code'],)).fetchone():
        return [f"DỪNG: mã {ROW['zq_code']} đã gắn cho dòng khác — không ghi"], False
    return [f"INSERT {ROW['id']}: zq_code={ROW['zq_code']}, name_vi={ROW['name_vi']}, "
            f"status={ROW['status']}, entity_type={ROW['entity_type']}, name_zh=NULL"], True


def apply(db):
    os.makedirs(BACKUP_DIR, exist_ok=True)
    backup = os.path.join(BACKUP_DIR, f"lineage_pre_t383_{datetime.now():%Y%m%d_%H%M%S}.db")
    shutil.copy2(db, backup)
    print(f"[backup] {backup}")
    conn = sqlite3.connect(db)
    try:
        with conn:
            conn.execute(
                "INSERT INTO vn_person_authority (id, ttl_filename, name_vi, zq_code, entity_type, status) "
                "VALUES (:id, :ttl_filename, :name_vi, :zq_code, :entity_type, :status)",
                ROW)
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
        return 1
    return apply(args.db)


if __name__ == '__main__':
    sys.exit(main())
