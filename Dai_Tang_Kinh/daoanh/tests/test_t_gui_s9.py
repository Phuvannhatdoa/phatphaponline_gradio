# -*- coding: utf-8 -*-
"""S9 Chưởng Ấn (đợt c): khóa thuật ngữ, mã phiên bản, khác biệt, ePub."""
import io
import os
import sqlite3
import sys
import unittest
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))
import or_draft_rules as ord_  # noqa: E402


class S9Test(unittest.TestCase):
    def test_locked_pairs_only_locked_rows(self):
        c = sqlite3.connect(':memory:')
        c.execute('CREATE TABLE translation_glossary (term_zh TEXT, term_vi TEXT, is_locked INTEGER)')
        c.executemany('INSERT INTO translation_glossary VALUES (?,?,?)',
                      [('禪', 'Thiền', 1), ('道', 'Đạo', 0), ('僧', '', 1)])
        self.assertEqual(ord_.s9_locked_pairs(c), [('禪', 'Thiền')])

    def test_locked_missing_detects_dropped_term(self):
        pairs = [('禪', 'Thiền'), ('道', 'Đạo')]
        s8 = 'Thiền sư truyền Đạo.'
        self.assertEqual(ord_.s9_locked_missing(s8, 'Thiền sư truyền Đạo, rất hay.', pairs), [])
        self.assertEqual(ord_.s9_locked_missing(s8, 'Sư truyền Đạo.', pairs), ['Thiền'])

    def test_locked_missing_ignores_terms_absent_from_s8(self):
        pairs = [('禪', 'Thiền')]
        self.assertEqual(ord_.s9_locked_missing('không có từ này', 'chữ khác', pairs), [])

    def test_version_code_stable_and_prefixed(self):
        a = ord_.s9_version_code('nội dung')
        self.assertEqual(a, ord_.s9_version_code('nội dung'))
        self.assertTrue(a.startswith('S9-') and len(a) == 15)
        self.assertNotEqual(a, ord_.s9_version_code('nội dung khác'))

    def test_diff_marks_changed_lines(self):
        d = ord_.s9_diff('dòng 1\ndòng 2', 'dòng 1\ndòng hai')
        ops = [(x['op'], x['text']) for x in d]
        self.assertIn((' ', 'dòng 1'), ops)
        self.assertIn(('-', 'dòng 2'), ops)
        self.assertIn(('+', 'dòng hai'), ops)

    def test_epub_is_valid_zip_with_mimetype_first(self):
        data = ord_.s9_epub_bytes('Tiêu đề', 'Đoạn một\nĐoạn hai', 'A001', 'S9-abc', 'h' * 64)
        z = zipfile.ZipFile(io.BytesIO(data))
        names = z.namelist()
        self.assertEqual(names[0], 'mimetype')
        self.assertEqual(z.read('mimetype').decode(), 'application/epub+zip')
        self.assertIn('Đoạn hai', z.read('OEBPS/c1.xhtml').decode('utf-8'))
        self.assertIn('S9-abc', z.read('OEBPS/content.opf').decode('utf-8'))


if __name__ == '__main__':
    unittest.main()
