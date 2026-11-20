# -*- coding: utf-8 -*-
"""Điểm ghi DUY NHẤT cho tên tiếng Việt của một người (person).

Nguồn tên chuẩn (SSOT) là people.name_vi — tên hiển thị trên hồ sơ và cây.
Mọi route ghi tên Việt đều gọi set_person_name_vi(), để một lần đổi tên cập nhật
đồng bộ:

  - people                 : name_vi (nguồn chuẩn)
  - name_vi_map            : name_vi + name_vi_final + approved_by/approved_at
  - vn_person_authority    : name_vi của các dòng cùng dila_id chưa bị thay thế
                             (status giữ nguyên — Admin duyệt riêng)
  - people_name_vi_history : ghi lại tên cũ → tên mới khi có thay đổi
  - person_hanviet_debug   : han_viet_legacy + trạng thái kiểm tra

Ngoại lệ: name_vi == '—' là dấu từ chối (sentinel). Chỉ ghi name_vi_map,
không đụng people/authority/lịch sử, đúng hành vi cũ của /update.

Module này không import app.py (app.py có side effect khi import), nên test được
trực tiếp trên DB tạm. Hàm KHÔNG commit — caller commit để giữ transaction.
"""
import sqlite3
from datetime import datetime

REJECT_SENTINEL = '—'
MODES = ('raise', 'final_only', 'fallback')


class NameViConflict(Exception):
    """name_vi đã gán cho ID khác cùng tên Hán (UNIQUE(name_vi, name_zh))."""

    def __init__(self, conflict_id):
        super().__init__(conflict_id)
        self.conflict_id = conflict_id


def _upsert_name_vi_map(conn, person_id, name_vi, name_zh, approved_by, mode, name_zh_given, now):
    """Ghi name_vi_map theo chế độ xung đột.

    raise       : đụng UNIQUE(name_vi, name_zh) → ném NameViConflict.
    fallback    : đụng UNIQUE → dòng đã có chỉ ghi name_vi_final (hành vi /update).
    final_only  : dòng đã có chỉ ghi name_vi_final, không đụng name_vi (hành vi xcm).
    """
    row = conn.execute(
        "SELECT id FROM name_vi_map WHERE dila_id = ? ORDER BY confidence DESC, id ASC LIMIT 1",
        (person_id,),
    ).fetchone()

    if row and mode == 'final_only':
        conn.execute(
            "UPDATE name_vi_map SET name_vi_final = ?, approved_by = ?, approved_at = ? WHERE id = ?",
            (name_vi, approved_by, now, row[0]),
        )
        return

    try:
        if row:
            if name_zh_given is not None:
                conn.execute(
                    "UPDATE name_vi_map SET name_vi = ?, name_vi_final = ?, name_zh = ?, "
                    "approved_by = ?, approved_at = ? WHERE id = ?",
                    (name_vi, name_vi, name_zh_given, approved_by, now, row[0]),
                )
            else:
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
        if mode == 'raise':
            conflict = conn.execute(
                "SELECT dila_id FROM name_vi_map WHERE name_vi = ? AND name_zh = ? AND dila_id != ?",
                (name_vi, name_zh, person_id),
            ).fetchone()
            raise NameViConflict(conflict[0] if conflict else "một ID khác")
        if row:
            conn.execute(
                "UPDATE name_vi_map SET name_vi_final = ?, approved_by = ?, approved_at = ? WHERE id = ?",
                (name_vi, approved_by, now, row[0]),
            )
        else:
            # Chưa có dòng và tên Việt đụng UNIQUE: lưu lại với name_zh NULL.
            conn.execute(
                "INSERT INTO name_vi_map (name_vi, name_vi_final, name_zh, dila_id, approved_by, approved_at, confidence, created_at) "
                "VALUES (?, ?, NULL, ?, ?, ?, 1.0, ?)",
                (name_vi, name_vi, person_id, approved_by, now, now),
            )


def _sync_authority(conn, person_id, name_vi):
    # Chỉ cập nhật dòng còn hiệu lực (chưa bị superseded). status giữ nguyên.
    conn.execute(
        "UPDATE vn_person_authority SET name_vi = ? "
        "WHERE dila_id = ? AND (superseded_by IS NULL OR superseded_by = '')",
        (name_vi, person_id),
    )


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


def set_person_name_vi(conn, person_id, name_vi, approved_by, on_conflict='raise',
                       name_zh=None, now=None):
    """Ghi tên Việt cho person_id vào mọi bảng liên quan.

    on_conflict: 'raise' | 'final_only' | 'fallback' (xem _upsert_name_vi_map).
    name_zh: nếu truyền thì ghi kèm name_vi_map.name_zh (hành vi /update).

    Trả về dict {"name_vi_final": ...}. Ném ValueError nếu đầu vào sai,
    LookupError nếu không có người trong bảng people, NameViConflict nếu mode='raise'
    và đụng UNIQUE.
    """
    name_vi = (name_vi or '').strip()
    if not person_id or not name_vi:
        raise ValueError("Thiếu person_id hoặc name_vi")
    if on_conflict not in MODES:
        raise ValueError("on_conflict không hợp lệ")
    now = now or datetime.now().isoformat()

    person = conn.execute("SELECT name_zh, name_vi FROM people WHERE id = ?", (person_id,)).fetchone()
    if not person:
        raise LookupError(f"Không có người {person_id} trong bảng people")
    name_zh_db = person[0] or ''
    name_vi_old = person[1]

    if name_vi == REJECT_SENTINEL:
        _upsert_name_vi_map(conn, person_id, name_vi, name_zh_db, approved_by,
                            'fallback', name_zh, now)
        return {"name_vi_final": name_vi}

    _upsert_name_vi_map(conn, person_id, name_vi, name_zh or name_zh_db, approved_by,
                        on_conflict, name_zh, now)
    conn.execute("UPDATE people SET name_vi = ? WHERE id = ?", (name_vi, person_id))
    _sync_authority(conn, person_id, name_vi)
    if (name_vi_old or '') != name_vi:
        conn.execute(
            "INSERT INTO people_name_vi_history (person_id, name_vi_old, name_vi_new, action, reason, created_at) "
            "VALUES (?, ?, ?, ?, NULL, ?)",
            (person_id, name_vi_old, name_vi, approved_by, now),
        )
    _sync_hanviet_debug(conn, person_id, name_vi)
    return {"name_vi_final": name_vi}
