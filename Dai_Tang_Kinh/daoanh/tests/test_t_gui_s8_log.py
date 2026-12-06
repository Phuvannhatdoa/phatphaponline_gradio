# -*- coding: utf-8 -*-
"""Nhật ký S8 (đợt b): chỉ thêm; trigger chặn UPDATE/DELETE; ghi cùng transaction."""
import os
import sqlite3
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))
import or_draft_rules as ord_  # noqa: E402


class S8LogTest(unittest.TestCase):
    def setUp(self):
        self.c = sqlite3.connect(':memory:')

    def tearDown(self):
        self.c.close()

    def test_write_and_read_back(self):
        ord_.s8_log_write(self.c, 'sign_accept', 'ceo@x', person_id='A1', draft_id=7,
                          draft_hash='h' * 64, detail='ok', at='2026-12-06T10:00:00')
        self.c.commit()
        row = self.c.execute("SELECT person_id, draft_id, event, actor, at, detail FROM dt_s8_log").fetchone()
        self.assertEqual(row, ('A1', 7, 'sign_accept', 'ceo@x', '2026-12-06T10:00:00', 'ok'))

    def test_update_is_blocked(self):
        ord_.s8_log_write(self.c, 'reject', 'ceo@x', person_id='A1', draft_id=1)
        self.c.commit()
        with self.assertRaises(sqlite3.Error):
            self.c.execute("UPDATE dt_s8_log SET event='x'")

    def test_delete_is_blocked(self):
        ord_.s8_log_write(self.c, 'reject', 'ceo@x', person_id='A1', draft_id=1)
        self.c.commit()
        with self.assertRaises(sqlite3.Error):
            self.c.execute("DELETE FROM dt_s8_log")

    def test_rollback_removes_log_row_with_main_action(self):
        # Ghi nhật ký nằm trong cùng transaction: lỗi/rollback thì không còn dòng nhật ký.
        ord_.s8_log_write(self.c, 'sign_accept', 'ceo@x', person_id='A1', draft_id=2)
        self.c.rollback()
        self.assertEqual(self.c.execute("SELECT COUNT(*) FROM dt_s8_log").fetchone()[0], 0)

    def test_append_only_multiple_events_keep_order(self):
        for ev in ('sign_accept', 'withdraw'):
            ord_.s8_log_write(self.c, ev, 'ceo@x', person_id='A1', draft_id=3)
        self.c.commit()
        evs = [r[0] for r in self.c.execute("SELECT event FROM dt_s8_log ORDER BY id")]
        self.assertEqual(evs, ['sign_accept', 'withdraw'])


if __name__ == '__main__':
    unittest.main()
