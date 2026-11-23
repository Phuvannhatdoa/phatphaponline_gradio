"""Đánh dấu 'invalidated' cho các bản dịch dila_card CŨ có identity_status='failed'.

Lý do: các dòng này được ghi TRƯỚC commit b04cbf55 (2026-11-15 20:41 +0700), khi code còn cho
phép lưu định danh failed. Đánh dấu invalidated là thao tác đảo ngược được (không xóa dòng).

Usage (chạy từ thư mục daoanh):
  python -X utf8 scripts/invalidate_legacy_failed_dila.py --backup <file.json>            # dry-run (mặc định)
  python -X utf8 scripts/invalidate_legacy_failed_dila.py --backup <file.json> --apply    # ghi

--backup: BẮT BUỘC khi --apply. Ghi trạng thái cũ của từng dòng để có thể hoàn tác.
Chỉ đổi cột status; giữ nguyên identity_status, translated_text và các cột khác.
"""
import argparse
import json
import os
import sqlite3
import sys
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DEFAULT_DB = os.path.join(ROOT, 'data', 'lineage.db')
# Thời điểm commit b04cbf55 (local +0700, cùng kiểu với timestamp DB)
CUTOFF = '2026-11-15T20:41:41'

SELECT_SQL = (
    "SELECT id, entity_id, status, identity_status, updated_at FROM translation_cache"
    " WHERE source_type='dila_card' AND identity_status='failed' AND status='auto'"
    " AND updated_at < ? ORDER BY id"
)


def find_rows(conn):
    return [dict(r) for r in conn.execute(SELECT_SQL, (CUTOFF,)).fetchall()]


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--db', default=DEFAULT_DB)
    ap.add_argument('--backup', help='đường dẫn file JSON sao lưu trạng thái cũ (bắt buộc với --apply)')
    ap.add_argument('--apply', action='store_true')
    args = ap.parse_args(argv)

    if args.apply and not args.backup:
        print('Từ chối: --apply cần --backup để lưu trạng thái cũ.', file=sys.stderr)
        return 2

    conn = (sqlite3.connect(args.db, timeout=10) if args.apply
            else sqlite3.connect(f'file:{args.db}?mode=ro', uri=True, timeout=10))
    conn.row_factory = sqlite3.Row
    try:
        rows = find_rows(conn)
        report = {
            'cutoff': CUTOFF, 'rows_found': len(rows), 'dry_run': not args.apply,
            'entities': sorted({r['entity_id'] for r in rows}),
            'ids': [r['id'] for r in rows],
        }
        if args.apply:
            backup = {'created_at': datetime.now().isoformat(), 'cutoff': CUTOFF, 'rows': rows}
            with open(args.backup, 'w', encoding='utf-8') as f:
                json.dump(backup, f, ensure_ascii=False, indent=2)
            ids = [r['id'] for r in rows]
            now = datetime.now().isoformat()
            for i in range(0, len(ids), 500):
                chunk = ids[i:i + 500]
                q = ','.join('?' * len(chunk))
                conn.execute(
                    f"UPDATE translation_cache SET status='invalidated', updated_at=?"
                    f" WHERE id IN ({q}) AND status='auto' AND identity_status='failed'",
                    [now] + chunk)
            conn.commit()
            report['backup'] = args.backup
    finally:
        conn.close()
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
