"""P1 — kiểm schema pending_name_slots trên SQLite trong bộ nhớ (không chạm DB thật)."""
import sqlite3
import unittest
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pending_name_schema import (  # noqa: E402
    PENDING_NAME_SLOTS_COLUMNS, ensure_pending_name_table)


class TestP1PendingNameSchema(unittest.TestCase):

    def setUp(self):
        self.conn = sqlite3.connect(':memory:')
        self.conn.row_factory = sqlite3.Row

    def tearDown(self):
        self.conn.close()

    def _columns(self):
        return [r['name'] for r in self.conn.execute('PRAGMA table_info(pending_name_slots)')]

    def test_creates_table_with_expected_columns(self):
        ensure_pending_name_table(self.conn)
        self.assertEqual(self._columns(), list(PENDING_NAME_SLOTS_COLUMNS))

    def test_idempotent_second_call_is_safe(self):
        ensure_pending_name_table(self.conn)
        ensure_pending_name_table(self.conn)
        self.assertEqual(self._columns(), list(PENDING_NAME_SLOTS_COLUMNS))

    def test_index_created(self):
        ensure_pending_name_table(self.conn)
        names = [r['name'] for r in self.conn.execute(
            "SELECT name FROM sqlite_master WHERE type='index' AND tbl_name='pending_name_slots'")]
        self.assertIn('idx_pns_hanzi_status', names)

    def test_default_status_is_open_and_insert_works(self):
        ensure_pending_name_table(self.conn)
        self.conn.execute(
            "INSERT INTO pending_name_slots (person_id, source_hanzi, created_at) VALUES (?,?,?)",
            ('A000111', '今辨', '2026-11-23T00:00:00'))
        row = self.conn.execute('SELECT status FROM pending_name_slots').fetchone()
        self.assertEqual(row['status'], 'open')

    def test_status_check_rejects_unknown_value(self):
        ensure_pending_name_table(self.conn)
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO pending_name_slots (person_id, source_hanzi, status, created_at)"
                " VALUES (?,?,?,?)", ('A000111', '今辨', 'pending_name', '2026-11-23'))

    def test_not_null_on_required_fields(self):
        ensure_pending_name_table(self.conn)
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO pending_name_slots (source_hanzi, created_at) VALUES (?,?)",
                ('今辨', '2026-11-23'))

    def test_does_not_touch_existing_tables(self):
        self.conn.execute('CREATE TABLE translation_cache (id INTEGER PRIMARY KEY, x TEXT)')
        self.conn.execute("INSERT INTO translation_cache (x) VALUES ('keep')")
        ensure_pending_name_table(self.conn)
        rows = [r['x'] for r in self.conn.execute('SELECT x FROM translation_cache')]
        self.assertEqual(rows, ['keep'])


if __name__ == '__main__':
    unittest.main()
