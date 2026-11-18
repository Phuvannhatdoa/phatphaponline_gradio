"""Nhật ký từng lần thử dịch theo (ID, loại nguồn, model) — bảng translation_runs.

Mục đích (2026-11-17): biết ID nào đã dịch bằng model nào để KHÔNG thử lại
khi chạy với nhà cung cấp khác, tránh tốn quota. Khác translation_cache
(mỗi ID 1 dòng, bị ghi đè khi đổi model), bảng này CHỈ THÊM, không ghi đè.

Thay đổi schema: bảng mới, bổ sung thuần (additive). Hoàn tác: DROP TABLE translation_runs.
"""
from datetime import datetime

TABLE = 'translation_runs'
VALID_RESULTS = ('done', 'identity_failed', 'fail', 'quota', 'error')

_DDL = f"""
CREATE TABLE IF NOT EXISTS {TABLE} (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    entity_id TEXT NOT NULL,
    source_type TEXT NOT NULL,
    model_id TEXT NOT NULL,
    prompt_version TEXT,
    rules_version TEXT,
    result TEXT NOT NULL,
    error_type TEXT,
    error TEXT,
    run_id TEXT,
    created_at TEXT NOT NULL
)
"""
_DDL_INDEX = (
    f"CREATE INDEX IF NOT EXISTS idx_{TABLE}_entity_model "
    f"ON {TABLE}(entity_id, source_type, model_id)"
)


def ensure_table(conn):
    """Tạo bảng + chỉ mục nếu chưa có. An toàn để gọi nhiều lần."""
    conn.execute(_DDL)
    conn.execute(_DDL_INDEX)


def record_run(conn, entity_id, source_type, model_id, result,
               prompt_version=None, rules_version=None,
               error_type=None, error=None, run_id=None):
    """Ghi 1 lần thử. Trả về id dòng vừa thêm. Ném ValueError nếu result không hợp lệ."""
    if result not in VALID_RESULTS:
        raise ValueError(f'result không hợp lệ: {result!r}')
    if not entity_id or not model_id:
        raise ValueError('thiếu entity_id hoặc model_id')
    ensure_table(conn)
    cur = conn.execute(
        f"INSERT INTO {TABLE} (entity_id, source_type, model_id, prompt_version, "
        f"rules_version, result, error_type, error, run_id, created_at) "
        f"VALUES (?,?,?,?,?,?,?,?,?,?)",
        (str(entity_id), str(source_type), str(model_id),
         prompt_version, rules_version, result,
         (error_type or None), ((error or '')[:300] or None),
         (run_id or None), datetime.now().isoformat(timespec='seconds')))
    return cur.lastrowid


def has_done_run(conn, entity_id, source_type, model_id):
    """True nếu cặp (ID, loại nguồn, model) đã có ít nhất 1 lần thành công."""
    ensure_table(conn)
    row = conn.execute(
        f"SELECT 1 FROM {TABLE} WHERE entity_id=? AND source_type=? AND model_id=? "
        f"AND result='done' LIMIT 1",
        (str(entity_id), str(source_type), str(model_id))).fetchone()
    return row is not None


def runs_for_entity(conn, entity_id, source_type=None):
    """Liệt kê các lần thử của 1 ID (mới nhất trước), để tra cứu."""
    ensure_table(conn)
    if source_type:
        rows = conn.execute(
            f"SELECT * FROM {TABLE} WHERE entity_id=? AND source_type=? ORDER BY id DESC",
            (str(entity_id), str(source_type))).fetchall()
    else:
        rows = conn.execute(
            f"SELECT * FROM {TABLE} WHERE entity_id=? ORDER BY id DESC",
            (str(entity_id),)).fetchall()
    return [dict(r) for r in rows]
