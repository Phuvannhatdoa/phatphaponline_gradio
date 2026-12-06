# -*- coding: utf-8 -*-
"""Thống kê tiến độ dịch ID người (đợt a, cập nhật đợt d): đếm thật; bản nháp = status ok; bảng thiếu ⇒ 0."""
import json
import os
import sqlite3
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))
import or_draft_rules as ord_  # noqa: E402

OK = json.dumps({'status': 'ok'})
BAD = json.dumps({'status': 'invalid_output'})


def make_conn(with_official=True):
    c = sqlite3.connect(':memory:')
    c.execute('CREATE TABLE people (id TEXT PRIMARY KEY, bio TEXT)')
    c.execute('CREATE TABLE openrouter_draft (id INTEGER PRIMARY KEY AUTOINCREMENT, person_id TEXT, '
              'model TEXT, source TEXT, draft TEXT)')
    if with_official:
        c.execute('CREATE TABLE person_official_translation (id INTEGER PRIMARY KEY AUTOINCREMENT, '
                  'person_id TEXT, is_active INTEGER)')
    people = [
        ('P1', '有傳記'),      # có tiểu sử, chưa nháp ok → cần dịch (có 1 nháp invalid)
        ('P2', '有傳記'),      # có tiểu sử, có nháp ernie ok
        ('P3', '有傳記'),      # có tiểu sử, có nháp ernie ok và đã nộp
        ('P4', ''),            # không tiểu sử
        ('P5', None),          # bio NULL
        ('P6', '   '),        # chỉ khoảng trắng
    ]
    c.executemany('INSERT INTO people VALUES (?,?)', people)
    c.executemany('INSERT INTO openrouter_draft (person_id, model, source, draft) VALUES (?,?,?,?)', [
        ('P1', 'baidu/ernie-5.5-flash-preview:free', 't531_draft', BAD),   # invalid: không tính là nháp
        ('P2', 'baidu/ernie-5.5-flash-preview:free', 't531_draft', OK),
        ('P3', 'baidu/ernie-5.5-flash-preview:free', 't531_draft', OK),
        ('P3', 'baidu/ernie-5.5-flash-preview:free', 't531_draft', OK),    # 2 nháp cùng ID → đếm 1 lần
        ('P4', 'other/model', 't531_draft', OK),                           # model khác: không tính ernie
        ('P6', 'baidu/ernie-5.5-flash-preview:free', 'legacy', OK),        # nguồn khác: không tính
    ])
    if with_official:
        c.executemany('INSERT INTO person_official_translation (person_id, is_active) VALUES (?,?)',
                      [('P3', 1), ('P3', 0), ('P2', 0)])
    return c


class ProgressCountsTest(unittest.TestCase):
    def test_counts(self):
        out = ord_.progress_counts(make_conn())
        self.assertEqual(out['total'], 6)
        self.assertEqual(out['need_translate'], 1)   # chỉ P1 (nháp invalid không làm P1 "đã có nháp")
        self.assertEqual(out['ernie_drafted'], 2)    # P2, P3 (P3 đếm 1 lần)
        self.assertEqual(out['published'], 1)        # P3 có is_active=1; P2 is_active=0 không tính

    def test_missing_official_table_counts_zero(self):
        out = ord_.progress_counts(make_conn(with_official=False))
        self.assertEqual(out['published'], 0)
        self.assertEqual(out['total'], 6)

    def test_empty_db_all_zero(self):
        c = sqlite3.connect(':memory:')
        out = ord_.progress_counts(c)
        self.assertEqual(out, {'total': 0, 'need_translate': 0, 'ernie_drafted': 0, 'published': 0})


if __name__ == '__main__':
    unittest.main()
