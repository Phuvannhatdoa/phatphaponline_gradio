"""Self-check KHÔNG đụng DB thật — dựng DB tạm cùng schema translation_runs +
people, rồi:
  1. Tái hiện bug thiếu conn.commit() (chứng minh root cause) và xác nhận
     cách fix (thêm conn.commit()) giữ được dòng sau khi close().
  2. Chạy ĐÚNG câu SQL dùng trong /daoanh/api/admin/dila_translate_errors
     (copy nguyên văn từ app.py) trên vài case: identity_failed, fail,
     quota->timeout (2 lỗi), fail->done (phải RỜI khỏi danh sách lỗi),
     người không có row `people` (tên rỗng, không bịa).

Chạy: python -X utf8 scripts/t_dich_loi_selfcheck.py
Không ghi file nào ngoài DB tạm trong %TEMP% (tự xoá cuối bài).
"""
import os
import sys
import sqlite3
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # noqa (not needed, translation_runs ở cha)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from translation_runs import ensure_table, record_run, TABLE as TR_TABLE  # noqa: E402

FAILS = []


def check(label, cond):
    status = 'PASS' if cond else 'FAIL'
    print(f'[{status}] {label}')
    if not cond:
        FAILS.append(label)


def test_commit_bug_repro():
    """Chứng minh: INSERT không commit() + close() -> mất dòng (bug cũ).
    INSERT có commit() + close() -> dòng còn (fix)."""
    path = os.path.join(tempfile.gettempdir(), 't_dich_loi_commit_bug.db')
    if os.path.exists(path):
        os.remove(path)
    # --- Case bug: không commit ---
    conn = sqlite3.connect(path)
    ensure_table(conn)
    conn.commit()  # commit riêng việc tạo bảng, không liên quan bug
    record_run(conn, 'BUG_ID', 'dila_card', 'codex-cli', 'identity_failed',
               error_type='identity_failed', error='NAME_MISMATCH')
    conn.close()  # KHÔNG commit() trước close() — đúng như code cũ dòng ~22838
    conn2 = sqlite3.connect(path)
    row = conn2.execute(f"SELECT * FROM {TR_TABLE} WHERE entity_id='BUG_ID'").fetchone()
    conn2.close()
    check('Tái hiện bug: INSERT không commit() -> mất sau close()', row is None)

    # --- Case fix: có commit ---
    conn = sqlite3.connect(path)
    record_run(conn, 'FIX_ID', 'dila_card', 'codex-cli', 'identity_failed',
               error_type='identity_failed', error='NAME_MISMATCH')
    conn.commit()  # FIX — dòng mới thêm vào app.py
    conn.close()
    conn2 = sqlite3.connect(path)
    row = conn2.execute(f"SELECT * FROM {TR_TABLE} WHERE entity_id='FIX_ID'").fetchone()
    conn2.close()
    check('Fix: INSERT + commit() -> còn sau close()', row is not None)
    os.remove(path)


def _dila_translate_errors_query(conn, limit=50, offset=0):
    """Copy NGUYÊN VĂN câu SQL trong api_dila_translate_errors (app.py) để tự
    kiểm — nếu app.py đổi SQL mà quên đổi test này, assert dưới sẽ lệch, dễ
    phát hiện khi review diff."""
    total_row = conn.execute(
        f"SELECT COUNT(*) AS n FROM ("
        f"  SELECT t.entity_id FROM {TR_TABLE} t"
        f"  WHERE t.source_type='dila_card'"
        f"    AND t.id = (SELECT MAX(id) FROM {TR_TABLE} t2"
        f"                WHERE t2.entity_id=t.entity_id AND t2.source_type='dila_card')"
        f"    AND t.result != 'done'"
        f")"
    ).fetchone()
    total = total_row['n'] if total_row else 0

    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        f"SELECT t.entity_id, t.result, t.error_type, t.error, t.model_id, t.created_at,"
        f"       (SELECT COUNT(*) FROM {TR_TABLE} t3"
        f"        WHERE t3.entity_id=t.entity_id AND t3.source_type='dila_card') AS attempts"
        f" FROM {TR_TABLE} t"
        f" WHERE t.source_type='dila_card'"
        f"   AND t.id = (SELECT MAX(id) FROM {TR_TABLE} t2"
        f"               WHERE t2.entity_id=t.entity_id AND t2.source_type='dila_card')"
        f"   AND t.result != 'done'"
        f" ORDER BY t.created_at DESC"
        f" LIMIT ? OFFSET ?",
        (limit, offset)
    ).fetchall()
    return total, rows


def test_query_cases():
    path = os.path.join(tempfile.gettempdir(), 't_dich_loi_query.db')
    if os.path.exists(path):
        os.remove(path)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    ensure_table(conn)
    conn.execute("CREATE TABLE people (id TEXT PRIMARY KEY, name_zh TEXT, name_vi TEXT)")
    conn.execute("INSERT INTO people VALUES ('A000076','某甲','—')")
    conn.commit()

    # A000076: identity_failed duy nhất (case thật Admin báo)
    record_run(conn, 'A000076', 'dila_card', 'codex-cli', 'identity_failed',
               error_type='identity_failed', error='NAME_MISMATCH')
    # B000001: fail (missing_fields) rồi quota — lượt gần nhất phải là quota
    record_run(conn, 'B000001', 'dila_card', 'codex-cli', 'fail',
               error_type='missing_fields', error='death_note_vi, dynasty_vi')
    record_run(conn, 'B000001', 'dila_card', 'codex-cli', 'quota',
               error_type='quota_exceeded', error='codex_exit_1: rate limited')
    # C000002: fail rồi done -> PHẢI rời khỏi danh sách lỗi (chuyển "Đã lưu")
    record_run(conn, 'C000002', 'dila_card', 'codex-cli', 'fail',
               error_type='missing_fields', error='x')
    record_run(conn, 'C000002', 'dila_card', 'codex-cli', 'done')
    # D000003: không có row people -> tên phải trả rỗng, không suy đoán
    record_run(conn, 'D000003', 'dila_card', 'codex-cli', 'error',
               error_type='timeout', error='timeout')
    conn.commit()

    total, rows = _dila_translate_errors_query(conn)
    by_id = {r['entity_id']: dict(r) for r in rows}

    check('Tổng số ID lỗi = 3 (A,B,D — không tính C vì đã done)', total == 3)
    check('A000076 có trong danh sách lỗi', 'A000076' in by_id)
    check('A000076 error_type=identity_failed, attempts=1',
          by_id.get('A000076', {}).get('error_type') == 'identity_failed'
          and by_id.get('A000076', {}).get('attempts') == 1)
    check('B000001 lượt GẦN NHẤT là quota (không phải fail cũ), attempts=2',
          by_id.get('B000001', {}).get('result') == 'quota'
          and by_id.get('B000001', {}).get('attempts') == 2)
    check('C000002 KHÔNG còn trong danh sách lỗi (đã dịch lại thành công = done)',
          'C000002' not in by_id)
    check('D000003 error_type=timeout (nhánh timeout/502)',
          by_id.get('D000003', {}).get('error_type') == 'timeout')

    # Join tên: A000076 có people row -> tên lấy đúng; D000003 không có -> rỗng
    ids = list(by_id.keys())
    prows = conn.execute(
        "SELECT id, name_zh, name_vi FROM people WHERE id IN ({})".format(
            ','.join('?' * len(ids))), ids).fetchall()
    name_map = {p['id']: p for p in prows}
    check('A000076 lấy được name_zh từ people (không bịa)',
          name_map.get('A000076', {})['name_zh'] == '某甲')
    check('D000003 không có row people -> name_map rỗng (UI phải hiện "—", không bịa tên)',
          'D000003' not in name_map)

    conn.close()
    os.remove(path)


if __name__ == '__main__':
    test_commit_bug_repro()
    test_query_cases()
    print()
    if FAILS:
        print(f'{len(FAILS)} FAIL:', FAILS)
        sys.exit(1)
    print('ALL PASS')
