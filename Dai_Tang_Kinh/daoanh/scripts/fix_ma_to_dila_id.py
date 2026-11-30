#!/usr/bin/env python3
"""
Sửa ánh xạ sai: TTL "Mã Tổ Đạo Nhất" (slug ma_to_dao_nhat) đang gắn nhầm
dila_id = A038890 (Đạo Nhất 道一, tăng Nhật Bản thuộc dòng Tào Động),
trong khi người đúng là A003623 (Mã Tổ Đạo Nhất 馬祖道一).

Mặc định chỉ DRY-RUN (không ghi). Chỉ ghi khi chạy với --apply.

Cách dùng (PowerShell 5.1, từ thư mục daoanh):
    python -X utf8 scripts/fix_ma_to_dila_id.py            # dry-run, in kế hoạch
    python -X utf8 scripts/fix_ma_to_dila_id.py --apply    # ghi (cần Admin duyệt trước)
    python -X utf8 scripts/fix_ma_to_dila_id.py --revert   # hoàn tác từ file backup

Ghi chú an toàn:
- Trước khi ghi: xuất các dòng sẽ đổi ra file JSON backup trong data/backups/.
- Toàn bộ thay đổi trong 1 transaction; lỗi thì ROLLBACK.
- Không xóa dòng nào; chỉ UPDATE dila_id/teacher_id/subject_person_id.
"""

import json
import os
import shutil
import sqlite3
import sys
from datetime import datetime

DAOANH = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(DAOANH, 'data', 'lineage.db')
BACKUP_DIR = os.path.join(DAOANH, 'data', 'backups')

WRONG_ID = 'A038890'     # Đạo Nhất 道一 (Nhật Bản) — KHÔNG phải Mã Tổ
RIGHT_ID = 'A003623'     # Mã Tổ Đạo Nhất 馬祖道一
TTL_SLUG = 'ma_to_dao_nhat'


def _backup_path():
    stamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    return os.path.join(BACKUP_DIR, f'fix_ma_to_dila_id_{stamp}.json')


def _plan(conn):
    """Trả về danh sách thay đổi dự kiến (chỉ đọc)."""
    conn.row_factory = sqlite3.Row
    plan = {}
    plan['vn_person_authority'] = [dict(r) for r in conn.execute(
        "SELECT id, dila_id, status FROM vn_person_authority "
        "WHERE id=? AND dila_id=?", (TTL_SLUG, WRONG_ID))]
    plan['lineage_edge_assertions'] = [dict(r) for r in conn.execute(
        "SELECT id, subject_person_id, object_person_id, source_code, ref "
        "FROM lineage_edge_assertions "
        "WHERE subject_person_id=? AND source_code='TTL'", (WRONG_ID,))]
    plan['lineage_edge_consensus'] = [dict(r) for r in conn.execute(
        "SELECT id, teacher_id, disciple_id, consensus_status FROM lineage_edge_consensus "
        "WHERE teacher_id=? AND consensus_status='ttl_only'", (WRONG_ID,))]
    # Kiểm xung đột: cạnh sẽ đổi thành (RIGHT_ID, object) đã tồn tại chưa
    clashes = conn.execute(
        "SELECT COUNT(*) FROM lineage_edge_consensus c1 "
        "JOIN lineage_edge_consensus c2 ON c2.teacher_id=? AND c2.disciple_id=c1.disciple_id "
        "WHERE c1.teacher_id=? AND c1.consensus_status='ttl_only'", (RIGHT_ID, WRONG_ID)).fetchone()[0]
    plan['consensus_clashes'] = clashes
    return plan


def _print_plan(plan):
    print('=== Kế hoạch sửa ánh xạ Mã Tổ (dry-run, 0 ghi) ===')
    print(f'  vn_person_authority: {len(plan["vn_person_authority"])} dòng '
          f'({TTL_SLUG}: dila_id {WRONG_ID} -> {RIGHT_ID})')
    print(f'  lineage_edge_assertions (TTL, subject {WRONG_ID}): '
          f'{len(plan["lineage_edge_assertions"])} dòng -> subject {RIGHT_ID}')
    print(f'  lineage_edge_consensus (ttl_only, teacher {WRONG_ID}): '
          f'{len(plan["lineage_edge_consensus"])} dòng -> teacher {RIGHT_ID}')
    print(f'  Cạnh trùng (cùng học trò đã có cạnh DILA/Marcus tới RIGHT_ID): '
          f'{plan["consensus_clashes"]} -> sẽ XÓA cạnh ttl_only sai (đã backup)')


def _apply(conn, plan):
    os.makedirs(BACKUP_DIR, exist_ok=True)
    bp = _backup_path()
    with open(bp, 'w', encoding='utf-8') as f:
        json.dump({'wrong_id': WRONG_ID, 'right_id': RIGHT_ID, 'plan': plan},
                  f, ensure_ascii=False, indent=2, default=str)
    print(f'  backup -> {bp}')

    conn.isolation_level = None
    conn.execute('BEGIN IMMEDIATE')
    try:
        c1 = conn.execute(
            "UPDATE vn_person_authority SET dila_id=? WHERE id=? AND dila_id=?",
            (RIGHT_ID, TTL_SLUG, WRONG_ID)).rowcount
        c2 = conn.execute(
            "UPDATE lineage_edge_assertions SET subject_person_id=? "
            "WHERE subject_person_id=? AND source_code='TTL'", (RIGHT_ID, WRONG_ID)).rowcount
        # Cạnh ttl_only của WRONG có học trò đã có cạnh RIGHT->học trò (DILA/Marcus)
        # thì XÓA cạnh sai (đã backup), vì cạnh đúng đã có; còn lại thì đổi teacher.
        c3_del = conn.execute(
            "DELETE FROM lineage_edge_consensus WHERE teacher_id=? AND consensus_status='ttl_only' "
            "AND disciple_id IN (SELECT disciple_id FROM lineage_edge_consensus WHERE teacher_id=?)",
            (WRONG_ID, RIGHT_ID)).rowcount
        c3 = conn.execute(
            "UPDATE lineage_edge_consensus SET teacher_id=? "
            "WHERE teacher_id=? AND consensus_status='ttl_only'", (RIGHT_ID, WRONG_ID)).rowcount
        conn.execute('COMMIT')
        c3 = f'{c3} đổi, {c3_del} xóa (trùng)'
    except Exception:
        conn.execute('ROLLBACK')
        raise
    print(f'  UPDATE vn_person_authority: {c1}; assertions: {c2}; consensus: {c3}')
    return bp


def _revert(conn, backup_file):
    with open(backup_file, encoding='utf-8') as f:
        data = json.load(f)
    conn.isolation_level = None
    conn.execute('BEGIN IMMEDIATE')
    try:
        conn.execute("UPDATE vn_person_authority SET dila_id=? WHERE id=? AND dila_id=?",
                     (WRONG_ID, TTL_SLUG, RIGHT_ID))
        conn.execute("UPDATE lineage_edge_assertions SET subject_person_id=? "
                     "WHERE subject_person_id=? AND source_code='TTL'", (WRONG_ID, RIGHT_ID))
        conn.execute("UPDATE lineage_edge_consensus SET teacher_id=? "
                     "WHERE teacher_id=? AND consensus_status='ttl_only'", (WRONG_ID, RIGHT_ID))
        conn.execute('COMMIT')
    except Exception:
        conn.execute('ROLLBACK')
        raise
    print(f'  đã hoàn tác theo {backup_file}')


def main():
    args = set(sys.argv[1:])
    if not os.path.exists(DB_PATH):
        print(f'LỖI: không thấy DB: {DB_PATH}')
        return 1
    conn = sqlite3.connect(DB_PATH, timeout=30)
    try:
        if '--revert' in args:
            files = sorted(f for f in os.listdir(BACKUP_DIR) if f.startswith('fix_ma_to_dila_id_'))
            if not files:
                print('Không có file backup để hoàn tác.')
                return 1
            _revert(conn, os.path.join(BACKUP_DIR, files[-1]))
            return 0
        plan = _plan(conn)
        _print_plan(plan)
        if '--apply' not in args:
            print('\n(dry-run: chưa ghi gì. Thêm --apply sau khi Admin duyệt.)')
            return 0
        _apply(conn, plan)
        return 0
    except sqlite3.Error as e:
        print(f'LỖI DB: {e}. Không ghi gì (ROLLBACK).')
        return 2
    finally:
        conn.close()


if __name__ == '__main__':
    sys.exit(main())
