"""Backfill sổ pending_name_slots cho bản nháp dila_card cũ còn tên treo.

Usage (chạy từ thư mục daoanh):
  python -X utf8 scripts/pending_name_backfill.py                 # dry-run, KHÔNG ghi (mặc định)
  python -X utf8 scripts/pending_name_backfill.py --apply         # ghi sổ

Quy tắc AGENTS.md: sao lưu data/lineage.db TRƯỚC khi chạy --apply. Script không tự sao lưu.
"""
import argparse
import json
import os
import sqlite3
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from pending_name_resolver import backfill_slots  # noqa: E402


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--db', default=os.path.join(ROOT, 'data', 'lineage.db'))
    ap.add_argument('--apply', action='store_true', help='ghi sổ (mặc định chỉ xem trước)')
    args = ap.parse_args(argv)

    if args.apply:
        conn = sqlite3.connect(args.db, timeout=10)
    else:
        conn = sqlite3.connect(f'file:{args.db}?mode=ro', uri=True, timeout=10)
    conn.row_factory = sqlite3.Row
    try:
        report = backfill_slots(conn, dry_run=not args.apply)
    finally:
        conn.close()
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
