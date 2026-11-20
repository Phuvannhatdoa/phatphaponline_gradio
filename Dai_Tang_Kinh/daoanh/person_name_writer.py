# -*- coding: utf-8 -*-
"""Điểm ghi DUY NHẤT cho tên tiếng Việt của một người (person).

Trước đây mỗi route tự UPDATE riêng (people, name_vi_map, person_hanviet_debug),
nên sửa ở chỗ này mà chỗ kia không đổi. Từ nay mọi route ghi tên Việt đều gọi
set_person_name_vi(), để cập nhật đồng bộ ở một chỗ:

  - name_vi_map          : name_vi + name_vi_final + approved_by/approved_at
  - people               : name_vi (tên đang hiển thị trên hồ sơ và cây)
  - person_hanviet_debug : han_viet_legacy + trạng thái kiểm tra

Module này không import app.py (app.py có side effect khi import), nên test được
trực tiếp trên DB tạm. Hàm KHÔNG commit — caller commit để giữ transaction.
"""
import sqlite3
from datetime import datetime


class NameViConflict(Exception):
    """name_vi đã gán cho ID khác cùng tên Hán (UNIQUE(name_vi, name_zh))."""

    def __init__(self, conflict_id):
        super().__init__(conflict_id)
        self.conflict_id = conflict_id


def _sync_hanviet_debug(conn, person_id, name_vi):
    # Giữ nguyên logic cũ của api_admin_save_person_name_vi().
    conn.execute(
        "UPDATE person_hanviet_debug "
        "SET han_viet_legacy=?, "
        "    legacy_match_status=CASE WHEN lower(han_viet_charwise)=lower(?) THEN 'ok' ELSE 'differs' END, "
        "    han_viet_validation_status=CASE WHEN lower(han_viet_charwise)=lower(?) THEN 'valid' ELSE han_viet_validation_status END, "
        "    han_viet_validation_reason=CASE WHEN lower(han_viet_charwise)=lower(?) THEN '' ELSE 'legacy name_vi khác charwise' END "
        "WHERE person_id=?",
        (name_vi, name_vi, name_vi, name_vi, person_id),
    )


def _upsert_name_vi_map(conn, person_id, name_vi, name_zh, approved_by, on_conflict, now):
    row = conn.execute(
        "SELECT id FROM name_vi_map WHERE dila_id = ? ORDER BY confidence DESC, id ASC LIMIT 1",
        (person_id,),
    ).fetchone()

    if row and on_conflict == "final_only":
        # Xác nhận kiểu xcm: CHỈ ghi name_vi_final, không đụng name_vi/name_zh.
        conn.execute(
            "UPDATE name_vi_map SET name_vi_final = ?, approved_by = ?, approved_at = ? WHERE id = ?",
            (name_vi, approved_by, now, row[0]),
        )
        return

    try:
        if row:
            conn.execute(
                "UPDATE name_vi_map SET name_vi = ?, name_vi_final = ?, approved_by = ?, approved_at = ? WHERE id = ?",
                (name_vi, name_vi, approved_by, now, row[0]),
            )
        else:
            conn.execute(
                "INSERT INTO name_vi_map (name_vi, name_vi_final, name_zh, dila_id, approved_by, approved_at, confidence, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, 1.0, ?)",
                (name_vi, name_vi, name_zh, person_id, approved_by, now, now),
            )
    except sqlite3.IntegrityError:
        if on_conflict == "raise":
            conflict = conn.execute(
                "SELECT dila_id FROM name_vi_map WHERE name_vi = ? AND name_zh = ? AND dila_id != ?",
                (name_vi, name_zh, person_id),
            ).fetchone()
            raise NameViConflict(conflict[0] if conflict else "một ID khác")
        # final_only, chưa có dòng: INSERT lại với name_zh NULL (tránh UNIQUE).
        conn.execute(
            "INSERT INTO name_vi_map (name_vi, name_vi_final, name_zh, dila_id, approved_by, approved_at, confidence, created_at) "
            "VALUES (?, ?, NULL, ?, ?, ?, 1.0, ?)",
            (name_vi, name_vi, person_id, approved_by, now, now),
        )


def set_person_name_vi(conn, person_id, name_vi, approved_by, on_conflict="raise", now=None):
    """Ghi tên Việt cho person_id vào mọi bảng liên quan.

    on_conflict:
      - "raise": đụng UNIQUE(name_vi, name_zh) thì ném NameViConflict, không ghi gì.
      - "final_only": dòng đã có chỉ ghi name_vi_final; chưa có thì tạo dòng mới.

    Trả về dict {"name_vi_final": ...}. Ném ValueError nếu dữ liệu đầu vào sai,
    LookupError nếu không có người trong bảng people.
    """
    name_vi = (name_vi or "").strip()
    if not person_id or not name_vi or name_vi == "—":
        raise ValueError("Thiếu person_id hoặc name_vi hợp lệ")
    if on_conflict not in ("raise", "final_only"):
        raise ValueError("on_conflict không hợp lệ")
    now = now or datetime.now().isoformat()

    person = conn.execute("SELECT name_zh FROM people WHERE id = ?", (person_id,)).fetchone()
    if not person:
        raise LookupError(f"Không có người {person_id} trong bảng people")
    name_zh = person[0] or ""

    _upsert_name_vi_map(conn, person_id, name_vi, name_zh, approved_by, on_conflict, now)
    conn.execute("UPDATE people SET name_vi = ? WHERE id = ?", (name_vi, person_id))
    _sync_hanviet_debug(conn, person_id, name_vi)
    return {"name_vi_final": name_vi}
