"""P1 — schema bảng sổ theo dõi tên riêng treo (pending_name_slots).

Kế hoạch: docs/plans/pending-name-deferred-translation-plan.md §3.3.

Chỉ là sổ theo dõi chỗ đang chờ. Không thay thế vn_person_authority, không ghi translation_cache.
Bổ sung thuần (additive), chạy lại được (idempotent). Revert: DROP TABLE pending_name_slots.

Chưa gắn vào startup của app: việc gọi ensure_pending_name_table() trong app thuộc P3.
"""

PENDING_NAME_SLOTS_DDL = """
CREATE TABLE IF NOT EXISTS pending_name_slots (
  slot_id        INTEGER PRIMARY KEY,
  person_id      TEXT NOT NULL,
  source_hanzi   TEXT NOT NULL,
  entity_type    TEXT,
  run_id         INTEGER,
  status         TEXT NOT NULL DEFAULT 'open'
                   CHECK (status IN ('open', 'resolved', 'stale')),
  resolved_vi    TEXT,
  resolved_ref   TEXT,
  created_at     TEXT NOT NULL,
  resolved_at    TEXT
)
"""

PENDING_NAME_SLOTS_INDEX = """
CREATE INDEX IF NOT EXISTS idx_pns_hanzi_status
  ON pending_name_slots(source_hanzi, status)
"""

PENDING_NAME_SLOTS_COLUMNS = (
    'slot_id', 'person_id', 'source_hanzi', 'entity_type', 'run_id', 'status',
    'resolved_vi', 'resolved_ref', 'created_at', 'resolved_at',
)


def ensure_pending_name_table(conn):
    """Tạo bảng và index nếu chưa có. Gọi nhiều lần vẫn an toàn."""
    conn.execute(PENDING_NAME_SLOTS_DDL)
    conn.execute(PENDING_NAME_SLOTS_INDEX)
