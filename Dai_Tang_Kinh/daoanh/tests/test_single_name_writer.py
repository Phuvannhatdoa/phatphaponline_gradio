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
        self.conn.execute("INSERT INTO person_hanviet_debug VALUES ('A014516', '', 'Tuệ Nguyên', '', '', '')")
        self.conn.commit()

    def tearDown(self):
        self.conn.close()

    def _map_rows(self, dila_id):
        return [dict(r) for r in self.conn.execute(
            "SELECT * FROM name_vi_map WHERE dila_id = ?", (dila_id,))]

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
        people = self.conn.execute("SELECT name_vi FROM people WHERE id='A014516'").fetchone()
        self.assertEqual(people['name_vi'], 'Tuệ Nguyên')
        hv = self.conn.execute("SELECT han_viet_legacy, han_viet_validation_status FROM person_hanviet_debug").fetchone()
        self.assertEqual(hv['han_viet_legacy'], 'Tuệ Nguyên')
        self.assertEqual(hv['han_viet_validation_status'], 'valid')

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
        people = self.conn.execute("SELECT name_vi FROM people WHERE id='A014516'").fetchone()
        self.assertEqual(people['name_vi'], 'Báo Bản Tuệ Nguyên')

    def test_conflict_final_only_keeps_name_vi(self):
        self.conn.execute(
            "INSERT INTO name_vi_map (name_vi, name_vi_final, name_zh, dila_id, approved_by, confidence) "
            "VALUES ('Tuệ Nguyên', 'Tuệ Nguyên', '慧元', 'A999999', 'admin', 1)")
        self.conn.execute(
            "INSERT INTO name_vi_map (name_vi, name_vi_final, name_zh, dila_id, approved_by, confidence) "
            "VALUES ('Khác', 'Khác', '別的', 'A014516', 'admin', 0.5)")
        self.conn.commit()
        set_person_name_vi(self.conn, 'A014516', 'Tuệ Nguyên', approved_by='admin', on_conflict='final_only')
        self.conn.commit()
        row = self._map_rows('A014516')[0]
        self.assertEqual(row['name_vi'], 'Khác')          # không đụng name_vi
        self.assertEqual(row['name_vi_final'], 'Tuệ Nguyên')

    def test_missing_person_raises_lookup(self):
        with self.assertRaises(LookupError):
            set_person_name_vi(self.conn, 'A000000', 'Tên', approved_by='admin')

    def test_invalid_name_rejected(self):
        for bad in ('', '   ', '—', None):
            with self.assertRaises(ValueError):
                set_person_name_vi(self.conn, 'A014516', bad, approved_by='admin')


if __name__ == '__main__':
    unittest.main()
