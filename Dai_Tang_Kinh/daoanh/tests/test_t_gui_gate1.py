# -*- coding: utf-8 -*-
"""Gate 1 (S2): thuật ngữ glossary trong nguồn phải đã khóa (is_locked=1) mới được gọi model."""
import os
import sqlite3
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))
import or_draft_rules as ord_  # noqa: E402


def make_conn(rows):
    c = sqlite3.connect(':memory:')
    c.row_factory = sqlite3.Row
    c.execute('CREATE TABLE translation_glossary (id INTEGER PRIMARY KEY, term_zh TEXT, term_vi TEXT, is_locked INTEGER)')
    c.executemany('INSERT INTO translation_glossary (term_zh, term_vi, is_locked) VALUES (?,?,?)', rows)
    return c


class Gate1Test(unittest.TestCase):
    def test_all_locked_passes(self):
        c = make_conn([('臨濟', 'Lâm Tế', 1), ('禪', 'Thiền', 1)])
        self.assertEqual(ord_.gate1_unlocked_terms(c, '臨濟禪師'), [])

    def test_unlocked_term_in_source_blocks(self):
        c = make_conn([('臨濟', 'Lâm Tế', 1), ('禪', 'Thiền', 0)])
        self.assertEqual(ord_.gate1_unlocked_terms(c, '臨濟禪師'), ['禪'])

    def test_term_not_in_source_does_not_block(self):
        c = make_conn([('禪', 'Thiền', 0)])
        self.assertEqual(ord_.gate1_unlocked_terms(c, '臨濟'), [])

    def test_one_locked_row_is_enough_for_term(self):
        # Cùng Hán có 2 dòng: một khóa, một chưa → coi như đã khóa.
        c = make_conn([('禪', 'Thiền', 0), ('禪', 'Thiền Tông', 1)])
        self.assertEqual(ord_.gate1_unlocked_terms(c, '禪'), [])

    def test_empty_source_passes(self):
        c = make_conn([('禪', 'Thiền', 0)])
        self.assertEqual(ord_.gate1_unlocked_terms(c, ''), [])
        self.assertEqual(ord_.gate1_unlocked_terms(c, None), [])


if __name__ == '__main__':
    unittest.main()
