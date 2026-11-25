"""Test rule_check.check_rule — kiểm tra Hán Văn trước khi duyệt rule đề xuất (không DB thật)."""
import os
import sqlite3
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import rule_check  # noqa: E402


def _conn(rules=(), glossary=()):
    c = sqlite3.connect(':memory:')
    c.execute("CREATE TABLE translation_rules (id INTEGER PRIMARY KEY, rule_code TEXT, "
              "rule_text TEXT, status TEXT)")
    c.execute("CREATE TABLE translation_glossary (id INTEGER PRIMARY KEY, term_zh TEXT, "
              "term_vi TEXT, is_locked INTEGER)")
    for i, (code, text, status) in enumerate(rules, start=1):
        c.execute("INSERT INTO translation_rules VALUES (?,?,?,?)", (i, code, text, status))
    for zh, vi in glossary:
        c.execute("INSERT INTO translation_glossary (term_zh, term_vi, is_locked) VALUES (?,?,1)",
                  (zh, vi))
    return c


class ParseRule(unittest.TestCase):
    def test_valid_pattern(self):
        self.assertEqual(rule_check.parse_rule('Thiên Thai (天台) là địa danh núi.'),
                         ('Thiên Thai', '天台'))

    def test_fullwidth_brackets_accepted(self):
        self.assertEqual(rule_check.parse_rule('Thiên Thai （天台） là địa danh.'),
                         ('Thiên Thai', '天台'))

    def test_wrong_pattern_rejected(self):
        self.assertIsNone(rule_check.parse_rule('天台 nghĩa là Thiên Thai'))

    def test_no_han_in_parentheses_rejected(self):
        self.assertIsNone(rule_check.parse_rule('Thiên Thai (Tiantai) là địa danh.'))


class CheckRule(unittest.TestCase):
    def test_bad_format_blocks(self):
        r = rule_check.check_rule(_conn(), '天台 nghĩa là Thiên Thai')
        self.assertEqual(r['status'], 'BAD_FORMAT')
        self.assertTrue(r['blocking'])

    def test_no_human_evidence_warns_only(self):
        r = rule_check.check_rule(_conn(), 'Thiên Thai (天台) là địa danh.')
        self.assertEqual(r['status'], 'NO_HUMAN_EVIDENCE')
        self.assertFalse(r['blocking'])

    def test_human_conflict_blocks(self):
        c = _conn(glossary=[('天台', 'Thuỷ Phong')])
        r = rule_check.check_rule(c, 'Thiên Thai (天台) là địa danh.')
        self.assertEqual(r['status'], 'CONFLICT_HUMAN')
        self.assertTrue(r['blocking'])

    def test_human_match_passes(self):
        c = _conn(glossary=[('天台', 'Thiên Thai')])
        r = rule_check.check_rule(c, 'Thiên Thai (天台) là địa danh.')
        self.assertEqual(r['status'], 'PASS')
        self.assertFalse(r['blocking'])

    def test_active_rule_with_other_meaning_blocks(self):
        c = _conn(rules=[('R-OLD', 'Thuỷ Phong (天台) là địa danh.', 'active')])
        r = rule_check.check_rule(c, 'Thiên Thai (天台) là địa danh.', rule_id=99)
        self.assertEqual(r['status'], 'CONFLICT_ACTIVE')
        self.assertTrue(r['blocking'])

    def test_pending_rule_itself_not_a_conflict(self):
        c = _conn(rules=[(' R-NEW', 'Thiên Thai (天台) là địa danh.', 'pending')])
        r = rule_check.check_rule(c, 'Thiên Thai (天台) là địa danh.', rule_id=1)
        self.assertNotEqual(r['status'], 'CONFLICT_ACTIVE')


if __name__ == '__main__':
    unittest.main()
