# -*- coding: utf-8 -*-
"""Test điểm ghi duy nhất tên Việt (person_name_writer.set_person_name_vi).

Chạy trên DB sqlite tạm, KHÔNG đụng data/lineage.db thật.
"""
import sqlite3
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from person_name_writer import NameViConflict, set_person_name_vi  # noqa: E402

SCHEMA = """
CREATE TABLE people (id TEXT PRIMARY KEY, name_zh TEXT, name_vi TEXT);
CREATE TABLE name_vi_map (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name_vi TEXT NOT NULL, name_vi_final TEXT, name_zh TEXT, dila_id TEXT,
    approved_by TEXT, approved_at TEXT, confidence REAL DEFAULT 0, created_at TEXT,
    UNIQUE(name_vi, name_zh)
);
CREATE TABLE vn_person_authority (
    id TEXT PRIMARY KEY, ttl_filename TEXT, name_vi TEXT, name_zh TEXT,
    dila_id TEXT, status TEXT DEFAULT 'pending', superseded_by TEXT
);
CREATE TABLE people_name_vi_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT, person_id TEXT NOT NULL,
    name_vi_old TEXT, name_vi_new TEXT, lot TEXT, action TEXT, reason TEXT,
    source_id INTEGER DEFAULT 5, batch_id TEXT, created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE person_hanviet_debug (
    person_id TEXT PRIMARY KEY, han_viet_legacy TEXT, han_viet_charwise TEXT,
    legacy_match_status TEXT, han_viet_validation_status TEXT, han_viet_validation_reason TEXT
);
"""


class SingleNameWriterTest(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)
        self.conn.execute("INSERT INTO people VALUES ('A014516', '慧元', 'Báo Bản Tuệ Nguyên')")
        self.conn.execute("INSERT INTO vn_person_authority (id, ttl_filename, name_vi, dila_id, status) "
                          "VALUES ('bao_ban', 'x.ttl', 'Báo Bản Tuệ Nguyên', 'A014516', 'pending')")
        self.conn.execute("INSERT INTO person_hanviet_debug VALUES ('A014516', '', 'Tuệ Nguyên', '', '', '')")
        self.conn.commit()

    def tearDown(self):
        self.conn.close()

    def _map_rows(self, dila_id):
        return [dict(r) for r in self.conn.execute(
            "SELECT * FROM name_vi_map WHERE dila_id = ?", (dila_id,))]

    def _people_name(self):
        return self.conn.execute("SELECT name_vi FROM people WHERE id='A014516'").fetchone()['name_vi']

    def test_insert_map_and_sync_people_and_hanviet(self):
        res = set_person_name_vi(self.conn, 'A014516', ' Tuệ Nguyên ', approved_by='admin_person_edit')
        self.conn.commit()
        self.assertEqual(res['name_vi_final'], 'Tuệ Nguyên')
        rows = self._map_rows('A014516')
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['name_vi'], 'Tuệ Nguyên')
        self.assertEqual(rows[0]['name_vi_final'], 'Tuệ Nguyên')
        self.assertEqual(rows[0]['approved_by'], 'admin_person_edit')
        self.assertEqual(rows[0]['name_zh'], '慧元')
        self.assertEqual(self._people_name(), 'Tuệ Nguyên')
        hv = self.conn.execute("SELECT han_viet_legacy, han_viet_validation_status FROM person_hanviet_debug").fetchone()
        self.assertEqual(hv['han_viet_legacy'], 'Tuệ Nguyên')
        self.assertEqual(hv['han_viet_validation_status'], 'valid')

    def test_authority_name_synced_status_kept(self):
        set_person_name_vi(self.conn, 'A014516', 'Tuệ Nguyên', approved_by='admin')
        self.conn.commit()
        row = self.conn.execute("SELECT name_vi, status FROM vn_person_authority WHERE id='bao_ban'").fetchone()
        self.assertEqual(row['name_vi'], 'Tuệ Nguyên')
        self.assertEqual(row['status'], 'pending')

    def test_superseded_authority_rows_untouched(self):
        self.conn.execute("INSERT INTO vn_person_authority (id, ttl_filename, name_vi, dila_id, superseded_by) "
                          "VALUES ('old', 'y.ttl', 'Cũ', 'A014516', 'bao_ban')")
        set_person_name_vi(self.conn, 'A014516', 'Tuệ Nguyên', approved_by='admin')
        old = self.conn.execute("SELECT name_vi FROM vn_person_authority WHERE id='old'").fetchone()
        self.assertEqual(old['name_vi'], 'Cũ')

    def test_history_written_only_on_change(self):
        set_person_name_vi(self.conn, 'A014516', 'Tuệ Nguyên', approved_by='admin')
        set_person_name_vi(self.conn, 'A014516', 'Tuệ Nguyên', approved_by='admin')
        self.conn.commit()
        hist = self.conn.execute("SELECT name_vi_old, name_vi_new, action FROM people_name_vi_history").fetchall()
        self.assertEqual(len(hist), 1)
        self.assertEqual((hist[0]['name_vi_old'], hist[0]['name_vi_new'], hist[0]['action']),
                         ('Báo Bản Tuệ Nguyên', 'Tuệ Nguyên', 'admin'))

    def test_update_existing_row_keeps_single_row(self):
        set_person_name_vi(self.conn, 'A014516', 'Tuệ Nguyên', approved_by='admin')
        set_person_name_vi(self.conn, 'A014516', 'Huệ Nguyên', approved_by='admin_person_edit')
        self.conn.commit()
        rows = self._map_rows('A014516')
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['name_vi_final'], 'Huệ Nguyên')
        self.assertEqual(rows[0]['approved_by'], 'admin_person_edit')

    def test_conflict_raise_writes_nothing(self):
        self.conn.execute(
            "INSERT INTO name_vi_map (name_vi, name_vi_final, name_zh, dila_id, approved_by, confidence) "
            "VALUES ('Tuệ Nguyên', 'Tuệ Nguyên', '慧元', 'A999999', 'admin', 1)")
        self.conn.commit()
        with self.assertRaises(NameViConflict) as cm:
            set_person_name_vi(self.conn, 'A014516', 'Tuệ Nguyên', approved_by='work_verify_pass')
        self.assertEqual(cm.exception.conflict_id, 'A999999')
        self.conn.rollback()
        self.assertEqual(self._map_rows('A014516'), [])
        self.assertEqual(self._people_name(), 'Báo Bản Tuệ Nguyên')

    def test_final_only_keeps_name_vi_of_map(self):
        self.conn.execute(
            "INSERT INTO name_vi_map (name_vi, name_vi_final, name_zh, dila_id, approved_by, confidence) "
            "VALUES ('Khác', 'Khác', '慧元', 'A014516', 'admin', 0.5)")
        self.conn.commit()
        set_person_name_vi(self.conn, 'A014516', 'Tuệ Nguyên', approved_by='admin', on_conflict='final_only')
        self.conn.commit()
        row = self._map_rows('A014516')[0]
        self.assertEqual(row['name_vi'], 'Khác')
        self.assertEqual(row['name_vi_final'], 'Tuệ Nguyên')

    def test_fallback_on_conflict_writes_final_only(self):
        self.conn.execute(
            "INSERT INTO name_vi_map (name_vi, name_vi_final, name_zh, dila_id, approved_by, confidence) "
            "VALUES ('Tuệ Nguyên', 'Tuệ Nguyên', '慧元', 'A999999', 'admin', 1)")
        self.conn.execute(
            "INSERT INTO name_vi_map (name_vi, name_vi_final, name_zh, dila_id, approved_by, confidence) "
            "VALUES ('Khác', 'Khác', '慧元', 'A014516', 'admin', 0.5)")
        self.conn.commit()
        set_person_name_vi(self.conn, 'A014516', 'Tuệ Nguyên', approved_by='admin', on_conflict='fallback')
        self.conn.commit()
        row = self._map_rows('A014516')[0]
        self.assertEqual(row['name_vi'], 'Khác')
        self.assertEqual(row['name_vi_final'], 'Tuệ Nguyên')

    def test_name_zh_override_written_to_map(self):
        set_person_name_vi(self.conn, 'A014516', 'Tuệ Nguyên', approved_by='admin', name_zh='惠元')
        self.conn.commit()
        self.assertEqual(self._map_rows('A014516')[0]['name_zh'], '惠元')

    def test_reject_sentinel_only_touches_map(self):
        set_person_name_vi(self.conn, 'A014516', '—', approved_by='admin')
        self.conn.commit()
        row = self._map_rows('A014516')[0]
        self.assertEqual(row['name_vi_final'], '—')
        self.assertEqual(self._people_name(), 'Báo Bản Tuệ Nguyên')
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM people_name_vi_history").fetchone()[0], 0)
        self.assertEqual(self.conn.execute("SELECT name_vi FROM vn_person_authority").fetchone()['name_vi'],
                         'Báo Bản Tuệ Nguyên')

    def test_missing_person_raises_lookup(self):
        with self.assertRaises(LookupError):
            set_person_name_vi(self.conn, 'A000000', 'Tên', approved_by='admin')

    def test_invalid_input_rejected(self):
        for bad in ('', '   ', None):
            with self.assertRaises(ValueError):
                set_person_name_vi(self.conn, 'A014516', bad, approved_by='admin')
        with self.assertRaises(ValueError):
            set_person_name_vi(self.conn, 'A014516', 'Tên', approved_by='admin', on_conflict='bogus')


if __name__ == '__main__':
    unittest.main()
